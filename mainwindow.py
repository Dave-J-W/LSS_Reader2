from PyQt5 import uic, Qt#, QtGui, QtCore
import copy
import contextlib
import dataclasses
# from PyQt5.QtCore import *
# from PyQt5.QtGui import *
from PyQt5.QtGui import QIcon, QIntValidator, QDoubleValidator
from PyQt5.QtWidgets import QFileDialog, QProgressDialog, QMessageBox
from PyQt5.Qt import *
from spec_routines import specread, is_spec_file
from mca_routines import mcaread
from mplwidget import MplWidget, mesh, index_labels
import roipanel
from roipanel import RoiPanel
from matplotlib.widgets import MultiCursor
from mpl_toolkits.axes_grid1 import make_axes_locatable
import matplotlib.gridspec as gridspec
from TwoDDetector import TwoDDetector
from scipy.optimize import leastsq
from scipy.optimize import curve_fit
from scipy.interpolate import interp1d
from interp_compat import interp2d_linear   # scipy's interp2d was removed in SciPy 1.14
import scipy as sy
import pylab as pl
import numpy as np
import time
import os
import json
import glob
import sys
import matplotlib as mpl
from functools import partial
import traceback
import reader_log
from lss_core.resources import resource
from lss_core import stitching, reflectivity, normalise
from lss_core.fitcore import fluorescence
from lss_core import cuts, mcafiles, paths, scanaxes
from lss_core import mcaelements, mcaelements_store
from lss_core import pileup
from lss_core import residuals
from views import plot as V
from views import addendumtip
from views import helpmenu       # Help > Documentation and About, shared with the Experiment layout
from views import mcapresettips
from views import scanlist as scanlistmod   # the scan list's series helpers, shared with the Experiment layout
from views import heartbeat      # #743: a developer's instrument, off unless LSS_GUI_HEARTBEAT is set
from lss_core import plotstyle
from lss_core import gid as gidmod
from lss_core import pinhole
from lss_core.fitcore import peaks
from lss_core import workbook as workbookmod
from lss_core import readerlock
from lss_core import absorbers
from lss_core import alignment
from lss_core import images
from lss_core import pilatus3
from lss_core import preferences as prefs_store
from lss_core import progress as progressmod
import statusprogress
import mcaresults
from lss_core import procjob
from lss_core import fitlines
from lss_core import mcapresets
from lss_core import mcacompare
import prefsdialog
from prefsdialog import WrappingCheckBox, FittingScrollArea   # #479's classes, moved (#465 plan 3); still importable from here, where they were (a test imports WrappingCheckBox)
from lss_core import trends as trendmod
from lss_core import burn as burnmod
from lss_core import series as seriesmod
from lss_core import live as livemod
from lss_core import display
from lss_core.absorbers import ABSFAC_10KEV
from lss_core.monitor import gain_factor, scan_rate
from lss_core.experiment import monitor_factor, absorber_setting, pinhole_distance
from lss_core.errors import ErrorModel, MonitorModel, MonitorTerms, script_kw, ELECTRONICS
from lss_core import errors as errmod
#from TwoD_Integrate import integrate_2d


(Ui_MainWindow, QMainWindow) = uic.loadUiType(resource('mainwindow.ui'))

# per-frame lists built by updatePilImageList, one entry per row of the image list
FRAMELISTS=['pilAlpha', 'pilFileNames', 'pilFileQxs', 'pilFileQys', 'pilFileQzs', 'pilFrameNum', 'pilScanNum', 'pilTrueAlpha', 'pilX', 'pilY', 'pil_AbsNum', 'pil_Chi', 'pil_Dist', 'pil_Dth', 'pil_Gl2', 'pil_PDist', 'pil_Phi', 'pil_S1h', 'pil_S1v', 'pil_S4h', 'pil_S5h', 'pil_Sh', 'pil_Tth', 'pil_Wavelength']

from PyQt5.QtCore import Qt as _QtNS
from views.listitems import SCAN_ROLE, FRAME_ROLE, LABEL_ROLE, QZ_ROLE, itemScan, itemFrame, itemLabels, itemQz, tagImageItem  # noqa: F401  (moved to views.listitems, #525: reftab uses them too; importable from here as before)



def selectionDelayMs():
    """Delay before a change of the image-list selection is drawn
    ($LSS_READER_SELECTION_DELAY_MS, default 150; 0 draws at once)."""
    try:
        return max(0,int(os.environ.get('LSS_READER_SELECTION_DELAY_MS','150')))
    except ValueError:
        return 150


def runRemake(job):
    """In the worker thread (no Qt): remake one saved result from its recipe
    (lss_core.live) on an Experiment of the SPEC file as it is now: the
    window's, brought up to date by reading what the file gained since
    (#414; a new object, so the window's stays as it is), else a new one."""
    from lss_core.experiment import Experiment
    exp=job['exp'].refreshed() if job.get('exp') is not None else Experiment(job['spec'])
    call,res,used,pts=livemod.remake(job['recipe'],job['scans'],exp,job['then'],job['now'])
    kind,items=livemod.item_for(call,res,used)
    return kind,items,livemod.with_scans(job['recipe'],used,pts),res


def experimentNow(spec,held=None):
    """(key, Experiment) of SPEC file ``spec`` as it is now (#414): ``held``, the last such pair, when the file has
    not changed since; else its Experiment brought up to date (Experiment.refreshed: only what the file gained is
    read, as a new object) or, for another file, a new reading. No Qt (#477: the timeline's worker calls it).
    lss_core.experiment.experiment_now, the one source of the key (#743 step 4: a worker process calls it too)."""
    from lss_core.experiment import experiment_now
    return experiment_now(spec,held)


def timelineWork(progress,spec,held,fit_cache,want,rows,data,build_cache=None):
    """The timeline tab's reading (#477), on a worker: no Qt object is touched. ``held``: the window's (key,
    Experiment) of ``spec`` (experimentNow); ``fit_cache``: its sample-height fits (lss_core.timeline.build); ``want``:
    the remembered environment column (None: none remembered yet; '': "Environment: none" chosen, which is kept);
    ``rows``, ``data``: the workbook's saved results. Returns a dict: ``held``
    (the Experiment as it is now), ``tl``, ``columns`` (environment_columns), ``pick`` (the column drawn, '' for
    none: ``want`` if the file has it, else the first environment-like one), ``env`` (its ColumnTrack, or None) and
    ``reduced`` (reduced_items). Cancel stops it between its steps."""
    from lss_core import timeline as timelinemod
    p=progressmod.ensure(progress)
    p.start(4,'reading the file')
    held=experimentNow(spec,held)
    exp=held[1]
    p.step(text='scans, events and sample heights')
    tl=timelinemod.build(exp,fit_cache=fit_cache,cache=build_cache)  # build_cache: what the last build can lend (#502)
    p.step(text='the environment column')
    cols=timelinemod.environment_columns(exp)
    names=[c for c,_k,_e in cols]
    pick=want if (want=='' or want in names) else next((c for c,_k,env in cols if env),'')
    env=timelinemod.column_track(exp,pick) if pick else None
    p.step(text='saved results')
    reduced=timelinemod.reduced_items(tl,rows,data)
    p.step()
    return dict(held=held,tl=tl,columns=cols,pick=pick,env=env,reduced=reduced)


def timelineFrameCount(exp,n,listing):
    """The number of scan ``n``'s frames Experiment.frames finds, counted from ``listing`` (an
    lss_core.experiment.FrameListing kept by the window for its file, #477/#496: a folder is listed again only when
    its modification time changed, not once per burn per dose). None where Experiment.frames would raise."""
    try:
        return len(exp.frame_files(n,listing))
    except ValueError:
        return None


def timelineDoseWork(progress,spec,held,tl,width,notes,scales,folders=None):
    """F107's dose on the timeline (lss_core.timeline.dose_track) on a worker (#477): no Qt object is touched.
    ``held``: the window's (key, Experiment) of ``spec`` (experimentNow); ``width``: the beam's width typed in the
    Burn tab (mm), else from the slit scans (F109); the height from the sample-height scans. ``scales``: {(burn scan,
    its points, the frames found, beam, unit): (DoseScale, unit), or ('error', its message)}, kept by the window
    for its file, so that a live tick analyses only the burns that are new or grew (only the keys the last dose used
    stay). ``folders``: the image folders' listings (an lss_core.experiment.FrameListing), kept the same way;
    each folder is looked at once per dose. Returns (held, track, width, height, the height's
    source)."""
    from lss_core import dose as dosemod
    from lss_core import timeline as timelinemod
    p=progressmod.ensure(progress)
    p.start(2,'the beam')
    held=experimentNow(spec,held)
    exp=held[1]
    width=float(width or exp.beam_width().width_mm or 1.0)
    bh=exp.beam_height()
    height=bh.height_mm if bh.height_mm else dosemod.DEFAULT_HEIGHT_MM
    p.step(text='the dose of every scan and the burn tests')
    points={sp.scan: sp.points for sp in tl.spans}

    used=set()
    from lss_core.experiment import FrameListing
    folders=FrameListing() if folders is None else folders
    folders.new_pass()                              # each folder looked at once in this dose

    def scale_of(n,unit='photons'):
        try:
            frames=timelineFrameCount(exp,n,folders)   # the frames found now: more of them, a new analysis
        except Exception:
            frames=None
        key=(n,points.get(n),frames,(width,height),unit)
        used.add(key)
        if key not in scales:
            try:
                scales[key]=timelinemod.burn_scale(exp,n,(width,height),unit)
            except Exception as e:                  # kept too (its message: not analysed again at every tick)
                scales[key]=('error',str(e))
        got=scales[key]
        if isinstance(got,tuple) and got and got[0]=='error':
            raise ValueError(got[1])                # a new exception each time: a kept one would grow its traceback
        return got
    with p.stage(1) as part:                        # stepped per scan and per burn: Cancel stops it at once (#495)
        track=timelinemod.dose_track(exp,tl,(width,height),notes=notes,scale_of=scale_of,progress=part)
    for key in [k for k in scales if k not in used]:
        del scales[key]                             # only what this dose used stays
    return held,track,width,height,bh.source


def scanRanges(values):
    """'6-9, 11' for scan numbers: consecutive runs written as ranges."""
    v=sorted(int(x) for x in values)
    out=[]
    k=0
    while k<len(v):
        j=k
        while j+1<len(v) and v[j+1]==v[j]+1:
            j+=1
        out.append(str(v[k]) if j==k else '%d-%d' % (v[k],v[j]))
        k=j+1
    return ', '.join(out)


from lss_core.naming import listText     # moved to lss_core.naming (#525: burntabs uses it too); importable from here as before

class DoubleValidator(QDoubleValidator):
    def __init__(self, parent, bottom=0):
        QDoubleValidator.__init__(self, parent, bottom=bottom)
        self.bottom=bottom

    def validate(self, text, pos):
        try:
            if float(text)>= self.bottom:
                state = QDoubleValidator.Acceptable
            else:
                state = QDoubleValidator.Invalid
        except:
            state = QDoubleValidator.Invalid
        return state, text, pos


class IntValidator(QIntValidator):
    def __init__(self, parent, bottom=0):
        QIntValidator.__init__(self, parent, bottom=bottom)
        self.bottom=bottom

    def validate(self, text, pos):
        try:
            if float(text)>= self.bottom:
                state = QIntValidator.Acceptable
            else:
                state = QIntValidator.Invalid
        except:
            state = QIntValidator.Invalid
        return state, text, pos




from burntabs import BurnTabs, BurnRestart     # the burn test's methods, moved out (#525); BurnRestart importable from here as before
from reftab import RefTab     # the Reflectivity tab's methods, moved out (#525)
from lss_core.fitlines import WIDTHS as MCA_WIDTHS, ESCAPES as MCA_ESCAPES, escape_key  # moved to lss_core.fitlines (#399); importable from here as before
from views.mcapresettips import MCA_ESCAPE_TEXT, MCA_WIDTH_TEXT     # the MCA Fit options' choices (#636; importable from here as before)


class _SplitterHandleSheet(QObject):
    """Draws a splitter's handles made after keepSplitter (#585): a handle is a child widget of its splitter."""

    def __init__(self,sheet,parent=None):
        super().__init__(parent)
        self.sheet=sheet

    def eventFilter(self,obj,event):
        if event.type()==QEvent.ChildPolished and isinstance(event.child(),QSplitterHandle):
            if event.child().styleSheet()!=self.sheet:
                event.child().setStyleSheet(self.sheet)
        return False


class MainWindow (QMainWindow, BurnTabs, RefTab):
    """MainWindow inherits QMainWindow, the burn test's methods from burntabs.BurnTabs and the Reflectivity tab's from
    reftab.RefTab (#525)"""

    # #884: the Experiment layout's GID › Map & cuts (classic) borrows the Pilatus and Line/Area Cuts pages while it is
    # on show (expgui/gidclassic.py); these say what the old code did, so that the layout follows it. The old GUI
    # itself connects nothing to them.
    cutsPageShown=pyqtSignal()      # showCutsPage: the Line/Area Cuts page put in front
    dockShown=pyqtSignal(str)       # dockWindow: a dock shown, by its key ('worksheet', 'cutfit', ...)
    gidMapDrawn=pyqtSignal()        # pilGIDPlot: the GID map drawn on its page
    notified=pyqtSignal(str,str)    # notify: (text, level) of every message, said in the layout while it borrows

    def __init__ (self, parent = None, ngui = True):
        """``ngui`` False: the ngui prototype does not open with the window, whatever its preference (a start in the
        Experiment layout, LSS_Reader.create_app)."""
        QMainWindow.__init__(self, parent)
        import mplwidget
        # the owner (2026-11-30, #299): the tabs at the menu bar's size. On Windows the menu bar has the system
        # menu font (Segoe UI 9 pt) and tab bars the dialog font (about 8 pt); every tab bar now takes the menu
        # bar's, and the plots' text follows (F111, from the tab bars' font)
        QApplication.setFont(QApplication.font('QMenuBar'),'QTabBar')
        self.plotFontPt=mplwidget.match_plot_fonts()   # owner, 2026-11-26: plot text at least the tabs' size
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.pilatus=TwoDDetector('Pilatus')
        np.seterr(invalid='ignore',divide='ignore')
        self.mcaDirName='vortex'
        self.pilDirName='pilatus'
        self.beamline='APS-15IDC'
        self.specData={}
        self.specPar={}
        self.startLineNum=0
        self.endScanNum=0
        self.refData=[]
        self.refInfo=[]
        self.det=None   #set to 'Pilatus' once images are loaded
        self.refQzSelectedItems=[]
        self.reffnames=[]
        self.mcaIntData=[]
        self.mcaScanTau=None            # #421: (that elements data, its pileup.ScanTau): the scan's own tau, valid while it is kept
        self.mcaElementsData=None       # #570: the per-element fit (lss_core.mcaelements_store.ElementsData); preference mca_elements
        self.resetMcaElements()
        self.refQc=float(self.ui.refQcLineEdit.text())
        addendumtip.tip(self.ui.AbsFacLineEdit,'Transmission factor per absorber unit; SPEC #A gives the absorber in these units.',
                        'main.absorber-ratio')
        self.ui.AbsFacLineEdit.setText(str(ABSFAC_10KEV))
        self.absfac=float(self.ui.AbsFacLineEdit.text())
        # the factor in use is the one the field shows, however it was set
        # (typed, or preset when a SPEC file with Pilatus images is opened)
        self.ui.AbsFacLineEdit.textChanged.connect(self.absFacChanged)
        self.reffiles=[]
        self.selectedBgFrameNums=[]
        self.selectedreffiles_rows=[]
        self.mcafitplotstatus = 0
        self.mcafiles=[]
        self.mcafnames=[]
        self.selectedMcaScanNums=[]
        self.nomMcaData={}            # normalised MCA frames of the last plot
        self.selectedmcafiles_rows=[]
        self.selectedScans=[]         # scan list items / numbers selected in the Scan list
        self.selectedScanNums=[]
        self.scanlines=[]
        self.scanCenter={}
        self.cutData={}               # filled by the Line/Area cut
        self.cutRejection=None
        self.selectedPilFramesNums=[]
        self.pilScanNum=[]
        self.selectedplotfiles_rows=[]
        self.ui.PlotWidget.setCurrentWidget(self.ui.specPlotTab)
        self.directory=os.getcwd()
        self.pilGIDshow=0
        self.pilGISAXSshow=0
        self.pilmovieindex=0
        self.refpatchindex=0
        self.formfactor_r=0
        self.formfactor_rxy=0
        self.formfactor_rz=0
        self.mcafitstatus=0
        self.mcafitallstatus=0
        self.fitplotstatus = 0
        self.cutDirItems=['Q H Cut [Qz_min : Qz_max]', 'Q V Cut [Qxy_min : Qxy_max]', 'Pix H Cut [Pix_bottom : Pix_top]', 'Pix V Cut [Pix_left : Pix_right]']
        self.ui.pilCutDirComboBox.clear()
        self.ui.pilCutDirComboBox.addItems(self.cutDirItems)
        addendumtip.tip(self.ui.pilCutDirComboBox,'The cut direction; choosing one puts its default range in the box.',
                        'pilatus.cut-direction')
        self.plotfiles=[]
        self.twodplotfiles=[]
        self.selected2dplotfiles_rows=[]   # rows selected in the 2D_Plot file list
        self.plot2dindex=None               # None until a 2d data file has been plotted
        self.halftab='      '
        self.xyzformat='x=%.3f,y=%.3f,z=%.2e'
        # mpl.rc('axes',color_cycle=['b','r','g','c','m','y','k'])
        self.ui.plotMoveUpPushButton.setIcon(QIcon(resource('arrow_up.png')))
        self.ui.plotMoveDownPushButton.setIcon(QIcon(resource('arrow_down.png')))
        self.prefs=prefs_store.load()           # before the signals: the fit controls read their options from it
        self.applyPlotWeight()                  # the 1D plots' line weight (lss_core.plotstyle), before any plot is drawn
        images.FLAT_FIELD_EXACT=not self.prefs.get('pilatus_ff_legacy',False)   # #390: PILATUS3 flat field exactly
        self.wrapReductionsForAutoSave()        # before the signals: every connection reaches the wrapped method
        self.init_signals()
        self.log=reader_log.get_logger()
        self.initPaneHost()
        self.initMessagePane()
        self.initScriptPane()
        self.initErrorPane()
        self.initMonitorGainOption()
        self.initAbsFacFromEnergy()
        self.initPreferences()
        self.initExportAll()
        self.initNextStep()
        self.initToolsMenu()
        self.initPilDisplay()
        self.initPilMovie()
        self.initRoiPanels()
        self.gidParams=gidmod.GIDParams()     # GID patch settings (worksheet, F61)
        self.gidRowMaxFollows=True            # the last GID row is the frames' last until another is typed (gidEffectiveParams)
        self.gidJoinLog=[]
        self.gidLevels=[]
        self.gidWorksheet=None
        self.burnDock=self.worksheetDock=self.cutfitDock=self.mcafitDock=None   # F95 B10: built when first shown (dockWindow)
        self.ui.gidComboBox.addItem('Save to workbook')
        self.initGIDButtons()
        self.initRefProvenance()
        self.initFresnelButtons()
        self.initCutAxis()
        self.initTimelineTab()
        self.initCompareTab()
        self.initDynamicsTab()
        self.initGidBurnTabs()          # #302: the GID tab and the Burn test tab, after Pilatus
        self.initWrapRows()             # #587: after every row's controls are in place, before the splitters
                                        # take their kept sizes (against the wrapped rows' least widths)
        self.initSplitters()            # #585: after every tab's widgets are in place
        self.initTabLook()              # #585: the tab bars look like the Experiment layout's
        self.initPlotOptions()          # F112: after the last tab is added
        self.initSpecPointLabels()
        self.initSpecPerSecond()
        self.specFileName=None
        self.initValidator()
        self.initStatusProgress()      # #398: the percent complete, left of the badges
        self.initStateBadges()
        self.nguiWindow=None
        self.hiddenForLayout=False      # the flip: hidden while its Experiment layout is the window on show
        self.closingNow=False           # in closeEvent: its layout's closeEvent does not close it again
        if ngui and self.prefs.get('ngui',False):
            self.setNgui(True)
        # #743: where the window stalls during Fit lines, measured; nothing is made unless LSS_GUI_HEARTBEAT is set
        heartbeat.install(self,pending=self.heartbeatPending,labels=self.heartbeatLabels)


    def init_signals(self):
        self.ui.actionAbout.triggered.connect(self.showAbout)
        # File > Quit and Help > Documentation were not connected (owner, 2026-11-23, Q-UI-A12)
        from PyQt5.QtGui import QKeySequence
        self.ui.actionQuit.setShortcut(QKeySequence('Ctrl+Q'))   # explicit: Windows has no standard Quit key
        addendumtip.tip(self.ui.actionQuit,'Closes the reader (Ctrl+Q).','main.quit')
        self.ui.actionQuit.triggered.connect(self.close)
        addendumtip.tip(self.ui.actionDocumentation,'Opens the quick-start guide: open, reduce, export.','main.documentation')
        self.ui.actionDocumentation.triggered.connect(self.showDocumentation)
        # #213 (owner, 2026-11-28): every error contribution, with example figures, per experiment type
        from PyQt5.QtWidgets import QAction
        act=QAction('Error contributions...',self)
        act.setObjectName('actionErrorContributions')
        addendumtip.tip(act,'Opens a window with every contribution to the error bars, its formula and example figures.',
                        'main.error-contributions')
        self.ui.menuHelp.insertAction(self.ui.actionDocumentation,act)
        act.triggered.connect(self.showErrorContributions)
        self.actionErrorContributions=act
        # the manual's Addendum, beside Documentation (owner, 2026-12-14; spec 2026-12-14-tooltip-addendum-design)
        act=QAction('Addendum...',self)
        act.setObjectName('actionAddendum')
        act.setToolTip(addendumtip.ACTION_TIP)
        acts=self.ui.menuHelp.actions()
        i=acts.index(self.ui.actionDocumentation)
        if i+1<len(acts):
            self.ui.menuHelp.insertAction(acts[i+1],act)
        else:
            self.ui.menuHelp.addAction(act)
        act.triggered.connect(lambda: __import__('views.addendumwindow',fromlist=['x']).open_addendum())
        self.actionAddendum=act
        self.ui.actionOpen_Spec_File.triggered.connect(lambda x:self.openSpecFile(fname=None))
        self.ui.speUpSpeFilePushButton.clicked.connect(self.updateSpecFile)
        self.ui.actionG_l2.triggered.connect(self.calg_l2)
        self.ui.actionG_l3.triggered.connect(self.calg_l3)
        self.ui.actionAbs_ratio.triggered.connect(self.calabsrat)
        self.ui.scanListWidget.itemSelectionChanged.connect(self.scanListChanged)
        self.ui.spLogXCheckBox.stateChanged.connect(self.updateSpecPlotData)
        self.ui.spLogYCheckBox.stateChanged.connect(self.updateSpecPlotData)
        self.ui.spGridCheckBox.stateChanged.connect(self.updateSpecPlotData)
        self.ui.spLegendCheckBox.stateChanged.connect(self.updateSpecPlotData)
        self.ui.spNCheckBox.stateChanged.connect(self.updateSpecPlotData)
        self.ui.spLegendLocComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        self.ui.spXComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        self.ui.spYComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        self.ui.spY2ComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        self.ui.spNComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        self.ui.spExportPushButton.clicked.connect(self.specSaveData)
        self.ui.scansLineEdit.returnPressed.connect(self.scanListInputChanged)
        self.ui.imageListWidget.itemSelectionChanged.connect(self.imageSelectedScanChanged)
        self.ui.mcaLogXCheckBox.stateChanged.connect(self.mcaPlotSettings)
        self.ui.mcaLogYCheckBox.stateChanged.connect(self.mcaPlotSettings)
        self.ui.mcaGridCheckBox.stateChanged.connect(self.mcaPlotSettings)
        self.ui.mcaLegendCheckBox.stateChanged.connect(self.mcaPlotSettings)
        self.ui.mcaNormComboBox.currentIndexChanged.connect(self.updateMcaPlotData)
        self.ui.mcaLegendLocComboBox.currentIndexChanged.connect(self.mcaPlotSettings)
        self.ui.mcaCalibCheckBox.stateChanged.connect(self.updateMcaPlotData)
        self.ui.mcaCalibConLineEdit.returnPressed.connect(self.updateMcaPlotData)
        self.ui.mcaCalibLinLineEdit.returnPressed.connect(self.updateMcaPlotData)
        self.ui.mcaCalibQuaLineEdit.returnPressed.connect(self.updateMcaPlotData)
        self.ui.mcaRanLineEdit.returnPressed.connect(self.updateMCAPlotVline)
        self.ui.gixSumCheckBox.stateChanged.connect(self.update2dPlots)
        addendumtip.tip(self.ui.gixSumCheckBox,'Sum the selected frames of one Qz: counts and monitors summed, then normalised once.',
                        'main.sum-all')
        self.initSumReject()
        self.ui.pilBPCiteSpinBox.valueChanged.connect(self.imageSelectedScanChanged)
        self.ui.pilBPCfacSpinBox.valueChanged.connect(self.imageSelectedScanChanged)
        self.ui.pilPinholeCheckBox.stateChanged.connect(self.update2dPlots)
        self.ui.pilPinholeCheckBox.blockSignals(True)
        self.ui.pilPinholeCheckBox.setChecked(True)      # pinhole geometry is the default (owner, 2026-11-18)
        self.ui.pilPinholeCheckBox.blockSignals(False)
        addendumtip.tip(self.ui.pilPinholeCheckBox,'Pinhole geometry (the default) for the horizontal angle of frames at Det_Th above 1 deg, in cuts and the GISAXS map.',
                        'pilatus.pinhole')
        self.ui.pilLogIntCheckBox.stateChanged.connect(self.update2dPlots)
        self.ui.imageSelectAllCheckBox.clicked.connect(self.selectAllImages)
        addendumtip.tip(self.ui.imageSelectAllCheckBox,'Select every frame (or spectrum) of the selected scans.',
                        'main.select-all-frames')
        self.ui.imageListWidget.clicked.connect(self.unSelectedAllImages)
        self.ui.scanListWidget.clicked.connect(self.scansClickedAgain)
        self.ui.pilSpecCheckBox.stateChanged.connect(self.update2dPlots)
        self.ui.pilCMapComboBox.currentIndexChanged.connect(self.update2dPlots)
        self.ui.pilMinLineEdit.returnPressed.connect(self.update2dPlots)
        self.ui.pilMaxLineEdit.returnPressed.connect(self.update2dPlots)
        self.ui.pilAxesComboBox.currentIndexChanged.connect(self.update2dPlots)
        self.ui.pilMinHorizontalSlider.sliderReleased.connect(self.updatePilMinSlider)
        self.ui.pilMaxHorizontalSlider.sliderReleased.connect(self.updatePilMaxSlider)
        self.ui.pilRefPushButton.clicked.connect(self.refPlotWin)
        self.ui.PlotWidget.currentChanged.connect(self.refTabShown)                 # #588
        self.ui.pilMergeSameQzCheckBox.stateChanged.connect(lambda _s:self.refFollowFrames())   # #588: regrouped
        addendumtip.tip(self.ui.pilRefPushButton,'Go to the Reflectivity tab and start a new list there from the selected frames.',
                        'pilatus.to-reflectivity')
        self.ui.pilRefPatchPushButton.clicked.connect(self.pilRefPatchData)
        self.ui.refSlitLineEdit.returnPressed.connect(self.refQzListSelectionChanged)
        self.ui.refBGOffLineEdit.returnPressed.connect(self.refQzListSelectionChanged)
        self.ui.refQzListWidget.itemSelectionChanged.connect(self.refQzListSelectionChanged)
        self.ui.refBGDirComboBox.currentIndexChanged.connect(self.refQzListSelectionChanged)
        self.ui.refAnalyzePushButton.clicked.connect(self.refAnalyze)
        self.ui.refBPCFacLineEdit.returnPressed.connect(self.refAnalyzeFromField)
        #self.ui.AbsFacLineEdit.returnPressed.connect(self.refDoBPC)
        self.ui.refAcceptPushButton.clicked.connect(self.updateRefDataList)
        self.ui.refAnalyzeAllPushButton.clicked.connect(self.refAnalyzeAll)
        self.ui.refDataListWidget.itemChanged.connect(self.updateRefPlotData)
        self.ui.refQcLineEdit.returnPressed.connect(self.refFieldTyped)
        self.ui.refQoffLineEdit.returnPressed.connect(self.refFieldTyped)
        self.ui.refRRFCheckBox.setChecked(True)      # #429 (owner, 2026-12-03): R/R_F on show by default
        self.ui.refRRFCheckBox.stateChanged.connect(self.updateRefPlotData)
        self.ui.refLogYCheckBox.stateChanged.connect(self.updateRefPlotData)
        self.ui.refQzSqrCheckBox.stateChanged.connect(self.updateRefPlotData)
        self.ui.refDelPushButton.clicked.connect(self.delRefDataList)
        self.ui.refSeaWinLineEdit.returnPressed.connect(self.refAnalyzeFromField)
        self.ui.refExportPushButton.clicked.connect(self.saveRefData)
        addendumtip.tip(self.ui.refRRFCheckBox,'Plot R divided by the Fresnel reflectivity of the Qc in the field.','ref.rrf')
        addendumtip.tip(self.ui.refExportPushButton,'Write the reflectivity as <name>_ref.txt and <name>_rrf.txt, the files XModFit reads.',
                        'ref.export')
        self.ui.refAddFilePushButton.clicked.connect(self.addRefFiles)
        self.ui.refRemoveFilePushButton.clicked.connect(self.removeRefFiles)
        self.ui.refRefFileListWidget.itemSelectionChanged.connect(self.updateSelectedRefFiles)
        self.ui.refLegendCheckBox.stateChanged.connect(self.updateRefPlotData)
        self.ui.refLegendLocComboBox.currentIndexChanged.connect(self.updateRefPlotData)
        self.ui.refCenLineEdit.returnPressed.connect(self.refAnalyzeFromField)
        # #839: what each control of the Reflectivity tab does, in its own words (about 30 had no tooltip)
        for name,said in (
                ('refQzListWidget','The Qz levels of the selected frames, each with its scan:frames and absorbers; pick '
                                   'one to show its frames, then Analyze it.'),
                ('refSlitLineEdit','The ROI\'s size in pixels, horizontal,vertical: the box summed around the reflected '
                                   'beam.'),
                ('refBGDirComboBox','Where the two background boxes sit beside the ROI: H left and right of it, V above '
                                    'and below.'),
                ('refBGOffLineEdit','How far the background boxes sit from the ROI, in degrees.'),
                ('refCenCheckBox','Use the centre typed beside it for the ROI, not the one the frame gives.'),
                ('refCenLineEdit','The ROI\'s centre in pixels, horizontal,vertical: the frame\'s own unless Cen(H,V) is '
                                  'ticked; Enter analyses again.'),
                ('refSeaWinLineEdit','The window searched for the reflected peak, in multiples of the ROI\'s size about its '
                                     'centre; Enter analyses again.'),
                ('refAnalyzePushButton','Find the peak in the frames at the selected Qz and sum the ROI less its '
                                        'background: R and its error appear below.'),
                ('refAcceptPushButton','Add the point analysed (Q, R, R_Err and the comment) to the reflectivity data.'),
                ('refAnalyzeAllPushButton','Analyze and Accept every Qz of the list once, in turn from the first.'),
                ('refQLineEdit','The Qz of the point analysed (1/\u00c5).'),
                ('refRLineEdit','The reflectivity of the point analysed: the ROI\'s counts less its background.'),
                ('refRErrLineEdit','The error of R.'),
                ('refPerRErrLineEdit','The error of R as a percentage of R.'),
                ('refComLineEdit','A comment kept with the point when it is accepted.'),
                ('refNormFacCheckBox','Divide the reflectivity by the factor beside it.'),
                ('refNormLineEdit','The factor the reflectivity is divided by when Norm Factor is ticked.'),
                ('refDelPushButton','Delete the selected rows of the reflectivity data.'),
                ('refDataListWidget','The reflectivity points so far: Qz, R, R_Err and their note; select rows to '
                                     'delete them.'),
                ('refNormRefListWidget','The patched reflectivity: Q, R, its error, the error in per cent and the '
                                        'scans.'),
                ('refRefFileListWidget','Reflectivity files added to compare with the data; select them to plot them.'),
                ('refAddFilePushButton','Add reflectivity files (_ref.txt, .ref, _rrf.txt) to plot beside the data.'),
                ('refRemoveFilePushButton','Remove the selected files from the list.'),
                ('refLogYCheckBox','Plot R on a log scale.'),
                ('refQzSqrCheckBox','Plot against Qz\u00b2 instead of Qz.'),
                ('refLegendCheckBox','Show the plot\'s legend.'),
                ('refLegendLocComboBox','Where the legend sits on the plot.')):
            getattr(self.ui,name).setToolTip(said)
        addendumtip.tip(self.ui.refQcLineEdit,'The critical Qz (1/\u00c5) the Fresnel reflectivity R_F is made with, '
                        'for R/RF and Qoff; Enter applies it.','ref.subphase')
        addendumtip.tip(self.ui.refQoffLineEdit,'The offset added to every point\'s Qz (1/\u00c5): typed, or set by the '
                        'way chosen beside it; Enter applies it.','ref.qoff-mode')
        self.ui.pilLineAreaPushButton.clicked.connect(self.lineAreaCut)
        self.ui.pilIntRangeLineEdit.returnPressed.connect(self.updateCutData)
        self.ui.cutLogXCheckBox.stateChanged.connect(self.updateCutPlotData)
        self.ui.cutLogYCheckBox.stateChanged.connect(self.updateCutPlotData)
        self.ui.cutGridCheckBox.stateChanged.connect(self.updateCutPlotData)
        self.ui.cutLegendCheckBox.stateChanged.connect(self.updateCutPlotData)
        self.setupCutFit()
        self.setupSeriesBox()
        self.setupLive()
        self.ui.cutLegendLocComboBox.currentIndexChanged.connect(self.updateCutPlotData)
        self.ui.cutErrorbarCheckBox.stateChanged.connect(self.updateCutData)
        self.ui.cutExportPushButton.clicked.connect(self.saveCutData)
        self.ui.cutOffsetCheckBox.stateChanged.connect(self.updateCutData)
        self.ui.cutOffsetLineEdit.returnPressed.connect(self.updateCutData)
        self.ui.mcaExportPushButton.clicked.connect(self.saveMcaData)
        self.ui.mcaOffsetCheckBox.stateChanged.connect(self.updateMcaPlotData)
        self.ui.mcaOffsetLineEdit.returnPressed.connect(self.updateMcaPlotData)
        self.ui.mcaFitPushButton.clicked.connect(self.mcaPeakFit)
        self.ui.mcaFitAllPushButton.clicked.connect(self.mcaPeakFitAll)
        self.ui.mcaSumAllPushButton.clicked.connect(self.mcaSumAll)
        self.ui.mcaAcceptPushButton.clicked.connect(self.mcaAcceptPeak)
        # owner, 2026-12-08: the result rows under column headers, a click on one shows its fit in the Fit check
        self.ui.mcaDataListWidget=mcaresults.ResultsList.replace(self.ui.mcaDataListWidget,
                                                                 x_name=lambda:str(self.ui.mcaXAxisComboBox.currentText()))
        self.ui.mcaDataListWidget.rowClicked.connect(self.mcaIntRowClicked)
        self.ui.mcaXAxisComboBox.setCurrentIndex(2)     # owner, 2026-12-08: the integrals against energy by default
        self.ui.mcaXAxisComboBox.currentIndexChanged.connect(self.updateMcaInt)
        self.ui.mcaDelPushButton.clicked.connect(self.mcaDelIntData)
        self.ui.mcaMergePushButton.clicked.connect(self.mcaIntMergeDia)
        self.ui.mcaExportIntPushButton.clicked.connect(self.mcaSaveIntData)
        self.ui.mcaAddFilePushButton.clicked.connect(self.addMcaFiles)
        self.ui.mcaRemoveFilePushButton.clicked.connect(self.removeMcaFiles)
        self.ui.mcaFileListWidget.itemSelectionChanged.connect(self.updateSelectedMcaFiles)
        self.ui.cutClearGraphPushButton.clicked.connect(self.clearCutGraph)
        self.ui.backgroundPushButton.clicked.connect(self.addBGImagestoList)
        self.ui.removePushButton.clicked.connect(self.removeBGImages)
        addendumtip.tip(self.ui.removePushButton,'Take the selected frames out of the Background list.',
                        'main.background-remove')
        self.ui.backgroundListWidget.itemSelectionChanged.connect(self.bgSelectionChanged)
        self.ui.bgSelectAllCheckBox.stateChanged.connect(self.bgSelectAll)
        self.ui.bgFacLineEdit.returnPressed.connect(self.imageSelectedScanChanged)   # re-read with the new factor, whichever detector
        self.ui.scanListWidget.doubleClicked.connect(self.displayScanInfo)
        self.ui.gidComboBox.activated.connect(self.pilGID)
        self.ui.gisaxsComboBox.activated.connect(self.pilGISAXS)
        self.ui.pilMoviePushButton.clicked.connect(self.pilMovieShow)
        self.ui.pilBurnPushButton.clicked.connect(self.pilBurnTest)
        self.ui.pilGioxsPushButton.clicked.connect(self.gioxsDisplay)
        self.ui.refNormFacCheckBox.stateChanged.connect(self.updateRefPlotData)
        self.ui.pilAspectComboBox.currentIndexChanged.connect(self.update2dPlots)
        self.ui.plotAddFilePushButton.clicked.connect(self.addPlotFile)
        self.ui.plotRemoveFilePushButton.clicked.connect(self.removePlotFile)
        self.ui.plotFileListWidget.itemSelectionChanged.connect(self.updateSelectedPlotFile)
        self.ui.plotLogXCheckBox.stateChanged.connect(self.updatePlotPlot)
        self.ui.plotLogYCheckBox.stateChanged.connect(self.updatePlotPlot)
        self.ui.plotGridCheckBox.stateChanged.connect(self.updatePlotPlot)
        self.ui.plotLegendCheckBox.stateChanged.connect(self.updatePlotPlot)
        self.ui.plotLegendLocComboBox.currentIndexChanged.connect(self.updatePlotPlot)
        self.ui.onedLabelSizeSpinBox.valueChanged.connect(self.updatePlotPlot)
        self.ui.onedTickSizeSpinBox.valueChanged.connect(self.updatePlotPlot)
        self.ui.onedStyComboBox.currentIndexChanged.connect(self.updatePlotPlot)
        self.ui.plotRSPushButton.clicked.connect(self.setPlotScale)
        self.ui.plotPFPushButton.clicked.connect(self.dataPeakFit)
        self.ui.plotMoveUpPushButton.clicked.connect(self.upPlotFile)
        self.ui.plotMoveDownPushButton.clicked.connect(self.downPlotFile)
        self.ui.graPushButton.clicked.connect(self.graPlotPlot)
        self.ui.savegraPushButton.clicked.connect(self.saveGraPlotData)
        self.ui.twodPlotAddFilePushButton.clicked.connect(self.add2dPlotFile)
        self.ui.twodPlotRemoveFilePushButton.clicked.connect(self.remove2dPlotFile)
        self.ui.twodPlotFileListWidget.itemSelectionChanged.connect(self.updateSelected2dPlotFile)
        self.ui.twodCMapComboBox.currentIndexChanged.connect(self.update2dPlotPlot)
        self.ui.twodLogIntCheckBox.stateChanged.connect(self.update2dPlotPlot)
        self.ui.twodMinHorizontalSlider.sliderReleased.connect(self.update2dPlotPlot)
        self.ui.twodMaxHorizontalSlider.sliderReleased.connect(self.update2dPlotPlot)
        self.ui.twodMinLineEdit.returnPressed.connect(self.update2dPlotPlot)
        self.ui.twodMaxLineEdit.returnPressed.connect(self.update2dPlotPlot)
        self.ui.twodUpdatePlotPushButton.clicked.connect(self.update2dIntPolData)
        self.ui.twodIntPolComboBox.currentIndexChanged.connect(self.update2dPlotPlot)
        self.ui.twodLabelSizeSpinBox.valueChanged.connect(self.update2dPlotPlot)
        self.ui.twodTickSizeSpinBox.valueChanged.connect(self.update2dPlotData)
        self.ui.twodColBarCheckBox.stateChanged.connect(self.update2dPlotPlot)
        self.ui.twodMinHorizontalSlider.sliderReleased.connect(self.update2dMinSlider)
        self.ui.twodMaxHorizontalSlider.sliderReleased.connect(self.update2dMaxSlider)
        self.ui.pilCutDirComboBox.currentIndexChanged.connect(self.updatePilCutRange)

    def initValidator(self):
        qdoublevalidator1 = DoubleValidator(self, bottom=1)
        qdoublevalidator0 = DoubleValidator(self, bottom=0)
        qintvaliator1 = IntValidator(self, bottom=1)
        self.ui.AbsFacLineEdit.setValidator(qdoublevalidator1)
        self.ui.bgFacLineEdit.setValidator(qdoublevalidator0)
        self.ui.pilSDDistLineEdit.setValidator(qdoublevalidator1)
       # self.ui.pilBPCfacLineEdit.setValidator(qintvaliator1)
        self.ui.pilMinLineEdit.setValidator(QDoubleValidator())
        self.ui.pilMaxLineEdit.setValidator(QDoubleValidator())
        self.ui.pilHSlitLineEdit.setValidator(qintvaliator1)
        self.ui.refBGOffLineEdit.setValidator(qdoublevalidator0)
        self.ui.refSeaWinLineEdit.setValidator(qdoublevalidator0)
        self.ui.refBPCFacLineEdit.setValidator(qintvaliator1)
        tip_it='Bad-pixel passes over every frame as it is read: 0 is off, 1 or 2 passes.'
        tip_fac='The threshold multiplier of the bad-pixel pass, 1 to 40; larger is gentler.'
        for w,tip,key in ((self.ui.pilBPCiteSpinBox,tip_it,'pilatus.bad-pixel-iterations'),
                          (self.ui.label_20,tip_it,'pilatus.bad-pixel-iterations'),
                          (self.ui.pilBPCfacSpinBox,tip_fac,'pilatus.bad-pixel-factor'),
                          (self.ui.label_35,tip_fac,'pilatus.bad-pixel-factor')):
            addendumtip.tip(w,tip,key)
        # F95 B3: the ROI's own pass, off by default; used, the factor is 10 (owner, 2026-12-02, #395; C62)
        self.ui.refBPCFacLineEdit.setText('10')
        self.ui.refBPCFacLineEdit.setPlaceholderText('10')
        self.setupRefBadPixelBox()
        addendumtip.tip(self.ui.refBPCFacLineEdit,'The factor of the ROI\'s own bad-pixel pass, used only when the box '
                        'beside it is ticked.','ref.bad-pixel-roi-factor')
        self.ui.refNormLineEdit.setValidator(qdoublevalidator0)
        self.ui.refQcLineEdit.setValidator(qdoublevalidator0)
        self.ui.refQoffLineEdit.setValidator(QDoubleValidator())
        self.ui.refQLineEdit.setValidator(qdoublevalidator0)
        self.ui.refRLineEdit.setValidator(QDoubleValidator())
        self.ui.refRErrLineEdit.setValidator(qdoublevalidator0)
        self.ui.cutOffsetLineEdit.setValidator(qdoublevalidator0)
        self.ui.mcaCalibConLineEdit.setValidator(QDoubleValidator())
        self.ui.mcaCalibLinLineEdit.setValidator(QDoubleValidator())
        self.ui.mcaCalibQuaLineEdit.setValidator(QDoubleValidator())
        self.ui.mcaOffsetLineEdit.setValidator(qdoublevalidator0)



    DOCS_URL=helpmenu.DOCS_URL

    def showDocumentation(self):
        """Help > Documentation: the quick-start guide (views.helpmenu, shared with the Experiment layout's Help
        menu since the Help gap, 2026-12-24)."""
        helpmenu.open_documentation(resource,lambda text:self.notify(text,title='Documentation'))

    def showAbout(self):
        """Help > About: the version, the commit and its time (views.helpmenu.about_text, shared with the layout)."""
        self.messageBox(helpmenu.about_text(resource),title='About')

    def openSpecFile(self,fname=None):
        self.ui.statusBar.clearMessage()       
        self.ui.imagesLabel.setText('Detector:')
        if fname is None:
            fname=QFileDialog.getOpenFileName(caption='Open Spec File')[0]
        if fname=='':
            return
        return self.openSpecFileNamed(fname)

    @heartbeat.run          # #828: opening a SPEC file is a run of the heartbeat (views.heartbeat), when it is on
    def openSpecFileNamed(self,fname):
        """openSpecFile's work once the file is named (File > Open after its dialog, the Tools menu, a test): a run of
        the heartbeat, so that its sections ('Open: ...', 'Read: ...', 'Series: ...') are recorded; the file dialog,
        which waits for the user, stays outside it."""
        if not is_spec_file(fname):
            # leave whatever is loaded untouched
            self.notify('"'+str(fname)+'" is not a SPEC file (it does not start with #F), or it cannot be read. Nothing was changed.')
            self.ui.statusBar.showMessage('Not a SPEC file')
            return
        if getattr(self,'mcaCountWaiters',None):
            # #828 (b): a save waits for the open file's MCA counts: it is written first (with the counts made here),
            # then this file is opened (mcaCountOpenAfterSave)
            self.mcaCountOpenAfterSave(fname)
            return
        self.specFileName=fname
        self.specWarmDrop()                   # #743 step 4: the last opening's reading ahead is never taken now
        self.mcaCountDrop()                   # #828 (b): nor its MCA spectra counts (another file, or this one again)
        self.mcaCountGrew=set()               # (nor its growth seen at the landing)
        if self.specFileName!='':
            self.mcaLiveClear()                # #743 (e): a stopped run's drawing and its mark go with the file
            self.mcaCheckElementClicked=None    # #743 ruling 2: the element last clicked, and a play that waited
            self.mcaCheckPlayHeld=None
            with heartbeat.section('Open: window cleared (clearAll)'):
                self.clearAll()
            with heartbeat.section('Open: the detector display reset (pilDisplayForFile)'):
                self.pilDisplayForFile(self.specFileName)   # a new SPEC file resets the display (F88)
            self.directory=str(QFileInfo(self.specFileName).absolutePath())
            self.directory_old=self.directory
            with heartbeat.section('Open: the log attached'):
                logpath,fallback=reader_log.attach_spec_log(self.specFileName)
            if fallback and logpath is not None:
                self.notify('The folder of the SPEC file cannot be written to. The log for this file is kept at '+logpath,title='Log')
            elif logpath is None:
                self.notify('No log file could be opened for this SPEC file.',title='Log')
            with heartbeat.section('Open: the reader lock taken'):
                self.takeReaderLockAtOpen()        # D1, the owner's revised Q5 (2026-11-25): the lock on opening
        else:
            try:
                self.directory=self.directory_old
            except:
                self.directory=os.getcwd()
        specData_old=self.specData
        specPar_old=self.specPar
        startLineNum_old=self.startLineNum
        # try:
        self.specData={}
        self.specPar={}
        self.startLineNum=0
        self.endScanNum=0
        with heartbeat.section('Open: readSpecFile'):
            self.readSpecFile()
        self.ui.specFileLabel.setText('SpecFile: '+paths.base(self.specFileName))
        self.scriptLine('exp = Experiment(%r)' % os.path.abspath(self.specFileName))
        with heartbeat.section('Open: MCA elements reset'):
            self.resetMcaElements()               # #570: a new file's own selection, none yet
        with heartbeat.section('Open: Fit setup model line'):
            self.mcaFitSetupResolved(None)        # #738: no fit with this file yet: the model line says so
        with heartbeat.section('Open: workbook settings restored'):
            self.restoreWorkbookSettings()        # #145: the settings this file was last reduced with
        with heartbeat.section('Open: MCA elements data restored'):
            self.restoreMcaElementsData()
        with heartbeat.section('Open: badges'):
            self.updateBadges()                   # #292: the monitor badge says when the file records no gain
        with heartbeat.section('Open: Live at opening'):
            self.liveAtOpen()                     # #434: Live on by default
        timeline=self.timelineOnShow()
        if not timeline:                      # #743 step 4: the window's Experiment read ahead, off the window's
            try:                              # thread (the timeline on show reads it itself, just below)
                self.specWarmStart()
            except Exception:                 # noqa: BLE001 (no reading ahead: the first use reads the file, as before)
                self.log.info('the reading ahead of %s not started',self.specFileName,exc_info=True)
        if timeline:
            # #499: the tab on show draws the file just opened (not the previous one's timeline), once the
            # opening is over (#477: the reading runs on a worker); a hidden tab reads it when shown
            QTimer.singleShot(0,self.updateTimeline)
        # except:
        #     self.specData=specData_old
        #     self.specPar=specPar_old
        #     self.startLineNum=startLineNum_old
        #     print("Either you have just loaded the old file or there is something wrong with Specfile reading")

        
    def clearAll(self):
        self.forgetImageSelection()
        # self.disconnect(self.ui.scanListWidget, SIGNAL('itemSelectionChanged()'),self.scanListChanged)
        self.ui.scanListWidget.itemSelectionChanged.disconnect(self.scanListChanged)
        # self.disconnect(self.ui.imageListWidget, SIGNAL('itemSelectionChanged()'),self.imageSelectedScanChanged)
        self.ui.imageListWidget.itemSelectionChanged.disconnect(self.imageSelectedScanChanged)
        # self.disconnect(self.ui.refQzListWidget, SIGNAL('itemSelectionChanged()'),self.refQzListSelectionChanged)
        self.ui.refQzListWidget.itemSelectionChanged.disconnect(self.refQzListSelectionChanged)
        # self.disconnect(self.ui.spXComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spXComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spYComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spYComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spY2ComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spY2ComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spNComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spNComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        self.ui.imageListWidget.clear()
        self.ui.statusBar.clearMessage()
        self.ui.scanListWidget.clear()
        self.ui.specPlotMplWidget.canvas.ax.clear()
        residuals.panel(self.ui.specPlotMplWidget.canvas.ax,False)   # F74: no fit, no residuals
        self.ui.spXComboBox.clear()
        self.ui.spYComboBox.clear()
        self.ui.spY2ComboBox.clear()
        self.ui.spNComboBox.clear()
        self.mcaDrawn=[]
        self.mcaSpectra.clear()             # #475: the spectra panel shows nothing
        self.ui.refBadPixListWidget.clear()
        self.ui.cutPlotMplWidget.canvas.ax.clear()
        residuals.panel(self.ui.cutPlotMplWidget.canvas.ax,False)
        self.ui.cutPlotMplWidget.canvas.draw()
        self.roiClearPanels()      # the ROI close-ups (F71), on both tabs
        self.ui.refQzListWidget.clear()
        # self.disconnect(self.ui.scanListWidget, SIGNAL('itemSelectionChanged()'),self.scanListChanged)
        self.ui.scanListWidget.itemSelectionChanged.connect(self.scanListChanged)
        # self.disconnect(self.ui.imageListWidget, SIGNAL('itemSelectionChanged()'),self.imageSelectedScanChanged)
        self.ui.imageListWidget.itemSelectionChanged.connect(self.imageSelectedScanChanged)
        # self.disconnect(self.ui.refQzListWidget, SIGNAL('itemSelectionChanged()'),self.refQzListSelectionChanged)
        self.ui.refQzListWidget.itemSelectionChanged.connect(self.refQzListSelectionChanged)
        # self.disconnect(self.ui.spXComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spXComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spYComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spYComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spY2ComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spY2ComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spNComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spNComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
         
        
    def readSpecFile(self):
        '''
        Reading spec File
        '''
        if self.specFileName is not None:
            progress=QProgressDialog('Reading scans form SPEC File:','Abort',0,100)
            self.placeOverScans(progress)
            progress.setWindowModality(Qt.WindowModal)
            progress.setWindowTitle('Wait')
            progress.setAutoClose(True)
            progress.setAutoReset(True)
            progress.setMinimum(1)
            mirror=statusprogress.MirroredDialog(progress,self.startProgress('Reading SPEC file'),self.repaintProgress)
            try:
                with heartbeat.section('Read: specread (the SPEC file parsed)'):
                    self.specRead=specread(self.specFileName,startLineNum=self.startLineNum, endScanNum=self.endScanNum, beamline=self.beamline,data=self.specData,par=self.specPar,progress=mirror)
            finally:
                mirror.finish()
        else:
            self.messageBox('Warning: There is no SPEC loaded!')
            return
        with heartbeat.section('Read: window cleared again (clearAll)'):
            self.clearAll()
        if self.startLineNum==0:
            inipil=0
        else:
            inipil=1
        self.startLineNum=self.specRead.endLineNum
        self.specData=self.specRead.Data
        self.specPar=self.specRead.Par
        self.endScanNum=self.specData['NumOfScans']
       # print self.endScanNum
        if self.specData['NumOfScans']==0:
            self.ui.statusBar.showMessage(self.specData['Message'])
        else:
            scannums=sorted(set(self.specData['ScanNums']))   # the scans that exist, whatever their numbering
            repeated=sorted(set(n for n in self.specData['ScanNums'] if self.specData['ScanNums'].count(n)>1))
            if len(repeated)>0:
                self.messageBox('Scan number(s) '+listText(repeated)+' appear more than once in this SPEC file. The last scan with each number is shown.')
            short=[n for n in scannums if isinstance(self.specPar.get(n),dict) and self.specPar[n].get('DroppedRows')]
            if short:   # spec_routines.complete_rows: one short line used to lose the whole scan
                self.notify('Scan(s) %s: a data line with a different number of values was left out (in a file '
                            'SPEC is still writing, usually the line being written).' % listText(short),
                            title='SPEC file',level='info')
            offl=[n for n in scannums if isinstance(self.specPar.get(n),dict) and self.specPar[n].get('LMismatch') is not None]
            if offl:    # lss_core.lattice: L should be Qz = (2π/λ)(sin In_Rot + sin Out_Rot)
                self.notify('Scan(s) %s: L differs from the Qz of In_Rot and Out_Rot by %+.1f %% (scan %d); is the SPEC '
                            'lattice the usual one (L = Qz)?' % (listText(offl),100*self.specPar[offl[0]]['LMismatch'],offl[0]),
                            title='SPEC file',level='warning')
            odd=[n for n in scannums if isinstance(self.specPar.get(n),dict) and self.specPar[n].get('LabelMismatch')]
            if odd:     # spec_routines: #L and the rows disagree; columns matched by position as before
                nl,nv=self.specPar[odd[0]]['LabelMismatch']
                self.notify('Scan(s) %s: #L names %d columns, the rows hold %d values (scan %d); columns are matched by '
                            'position, so a label with a space in it shifts the later ones.' % (listText(odd),nl,nv,odd[0]),
                            title='SPEC file',level='warning')
            nol=[n for n in scannums if isinstance(self.specPar.get(n),dict) and self.specPar[n].get('NoLLine')]
            if nol:     # spec_routines: a scan whose header has no #L line (#452), read as a scan with no columns
                self.notify('Scan(s) %s: no #L line, so no columns and no data (SPEC aborted the scan before its '
                            'first point, or is still writing its header).' % listText(nol),
                            title='SPEC file',level='info')
            self.scanlines=[self.specData[i]['ScanLine'] for i in scannums]
            first=self.ui.scanListWidget.count()
            with heartbeat.section('Read: scan list filled'):
                self.ui.scanListWidget.addItems(self.scanlines)
            for k,n in enumerate(scannums):
                self.ui.scanListWidget.item(first+k).setData(SCAN_ROLE,int(n))
            if np.any([self.specPar[i]['Detector']=='Vortex' for i in scannums]):
                if QDir(self.directory+'/'+self.mcaDirName).exists()==True:
                    self.mcaDir=self.directory+'/'+self.mcaDirName
                else:
                    self.messageBox('The folder "'+self.mcaDirName+'" was not found beside the SPEC file; please choose the folder with the MCA files.')
                    self.mcaDir=QFileDialog.getExistingDirectory(caption='Open MCA Directory')
                    if self.mcaDir=='':
                        self.mcaDir=self.directory+'/'+self.mcaDirName
                        self.messageBox('No MCA folder chosen: spectra of the fluorescence scans cannot be shown.')
                self.mcafhead=str(self.mcaDir)+'/'+paths.base(self.specFileName)+'_'
                self.mcaftail='_mca' 
                print("MCA data Found!!")
            if np.any([self.specPar[i]['Detector']=='Pilatus' for i in scannums]):
                if inipil==0:
                    self.pilDirs={}          # a new file: its folders are looked up again
                with heartbeat.section('Read: Pilatus folders resolved'):
                    self.resolvePilatusFolders(scannums)      # F17 (#237): pilatus/ for the 100K, pilatus1m/ for the 1M
                self.pilftail='.tif'
                print ("Pilatus Images Found!!")
                if inipil==0:
                    self.ui.refBGOffLineEdit.setText('0.5')   #preset the background    
                    self.ui.refSlitLineEdit.setText('21,11')  #preset the size of ROI
                    self.ui.refQcLineEdit.setText('0.0217') #preset the critical q
                    if not self.absFacEnergyCheckBox.isChecked():   # with "from E", the scans' energy sets it
                        self.ui.AbsFacLineEdit.setText(str(ABSFAC_10KEV)) # 50 um Al at 10 keV (was '1.42')
            with heartbeat.section('Read: series (frames and spectra counted on disk)'):
                # after the folders are known: it counts the frames and spectra on disk (#828 (b): the MCA files in
                # a job when worker processes are on)
                self.updateSeries(defer=self.mcaCountDefers())
            with heartbeat.section('Read: stale results checked'):
                self.checkStaleResults()
        self.ui.statusBar.showMessage('Done')
        self.scanCenter={}


    def forgetImageSelection(self):
        """The image list is about to be rebuilt: selections and results that
        refer to its rows are no longer valid. (The detector type and the
        reduced reflectivity are kept; they do not refer to list rows.)"""
        self.selectedPilFramesNums=[]
        self.selectedMcaScanNums=[]
        self.nomMcaData={}
        self.cutData={}
        self.pilData={}
        self.pilErrorData={}
        self.pilGIDshow=0
        self.pilGISAXSshow=0
        if hasattr(self,'pilMovieTimer'):
            self.pilMovieTimer.stop()

    # ---- scan series in the scan list (F39, review R2; owner, 2026-11-21) ----

    SERIES_TINT=scanlistmod.SERIES_TINT     # moved to views.scanlist: the Experiment layout's scan list tints too

    def setupSeriesBox(self):
        """A 'Series' list above the scan list: choosing a series selects its
        data scans as one action; each scan row says its series in a tooltip
        and carries a faint tint of its kind."""
        from PyQt5.QtWidgets import QComboBox
        box=QComboBox(self)
        box.setObjectName('seriesComboBox')
        addendumtip.tip(box,'The scan series of the file: the scans one experiment macro took together; choosing one selects its data scans.',
                        'main.series')
        box.addItem('Series: choose to select its scans')
        box.setEnabled(False)
        lay=self.ui.scanListWidget.parentWidget().layout()
        idx=lay.indexOf(self.ui.scanListWidget)
        inner=None
        if idx<0:                                   # the list sits in a nested layout
            for k in range(lay.count()):
                it=lay.itemAt(k)
                if it.layout() is not None and it.layout().indexOf(self.ui.scanListWidget)>=0:
                    inner=it.layout()
                    break
        target=inner if inner is not None else lay
        from PyQt5.QtWidgets import QCheckBox, QHBoxLayout
        row=QHBoxLayout()
        row.addWidget(box,1)
        whole=QCheckBox('Whole series',self)
        whole.setObjectName('seriesWholeCheckBox')
        whole.setChecked(bool(self.prefs.get('select_whole_series',True)))
        addendumtip.tip(whole,'Clicking a scan of a series selects all the data scans of that series.','main.whole-series')
        whole.toggled.connect(lambda on:self.setPreference('select_whole_series',bool(on)))
        row.addWidget(whole)
        target.insertLayout(max(target.indexOf(self.ui.scanListWidget),0),row)
        self.seriesWholeCheckBox=whole
        self.scanSelectionBefore=set()
        self.seriesUserAction=False
        self.ui.scanListWidget.viewport().installEventFilter(self)
        self.ui.scanListWidget.installEventFilter(self)
        box.activated.connect(self.selectSeries)
        self.ui.scanListWidget.itemSelectionChanged.connect(self.syncSeriesBox)
        self.seriesComboBox=box
        self.seriesList=[]

    def updateSeries(self,live=False,defer=False):
        """The series of the open file (lss_core.series.all_series) into the
        Series list and the scan rows' tooltips and tints.

        ``defer`` (the opening, #828 (b)): the MCA files with no count in the cache are counted by a job
        (mcaCountStart), their scans' counts unknown (None) in scanPoints until it lands. The series and the
        rows' tooltips are made from the scans' ScanInfo, not from scanPoints, so they do not wait for it.

        ``live`` (a live tick, liveRead; #493): the scans' ScanInfo is kept
        between readings (scan_info's cache), the series are worked out again
        only when a scan changed, and the list and the rows are filled again
        only when what they show changed (a new scan, a series' status or
        membership). At 3,000 scans that was 0.04-0.05 s of every tick."""
        from PyQt5.QtGui import QBrush, QColor
        box=getattr(self,'seriesComboBox',None)
        if box is None:
            return
        cache=self.__dict__.setdefault('_scanInfoCache',{})
        growing=self.liveOn()
        try:
            with heartbeat.section('Series: scan_info'):
                info=seriesmod.scan_info(self.specData,self.specPar,cache)
            points={x.num:x.points for x in info}
            self._scanPointsFrom=points                  # #828 (b): the SPEC points the counts are made from
            pending={}
            with heartbeat.section('Series: dataCounts (frames and spectra on disk)'):
                self.scanPoints=self.dataCounts(points,defer=defer,pending=pending)
            if defer and pending:
                with heartbeat.section('Series: MCA spectra count started (off the window\'s thread)'):
                    try:
                        self.mcaCountStart(pending,points)
                    except Exception:                    # noqa: BLE001 (no job: counted here, as before)
                        self.log.info('the MCA spectra count of %s not started',self.specFileName,exc_info=True)
                        self.mcaCountDrop()
                        self.scanPoints=self.dataCounts(points)
            last=getattr(self,'_seriesFrom',None)
            if live and last is not None and last[0]==info and last[1]==growing:
                found=last[2]                        # no scan changed: the same series
            else:
                with heartbeat.section('Series: all_series'):
                    found=seriesmod.all_series(info,growing=growing)   # live: the last series may be in progress
            self._seriesFrom=(info,growing,found)
        except Exception as e:                       # a nicety: the list works without it
            self.log.info('series not found: %s',e)
            found=[]
            self._seriesFrom=None
        self.seriesAll=found
        self.seriesList=[s for s in found if s.data_scans]
        shown=(len(self.scanlines),list(found))     # Series are dataclasses: == compares every field
        if live and shown==getattr(self,'_seriesShown',None):
            return                                   # the list and the rows show this already
        self._seriesShown=shown
        box.blockSignals(True)
        box.clear()
        box.addItem('Series: choose to select its scans' if self.seriesList else 'Series: none found')
        for k,s in enumerate(self.seriesList):
            box.addItem('%s: S# %s' % (s.label(),scanRanges(s.data_scans)))
            tip=['%s series %s%s' % (s.kind,s.id,' (guessed by the reader)' if s.inferred else '')]
            tip.append('scans %s%s' % (listText(s.data_scans),'' if s.n is None else ' of %d planned' % s.n))
            if s.aux:
                tip.append('other scans: '+', '.join('%d (%s)' % (n,r) for n,r in s.aux))
            tip.append('status: %s%s' % (s.status.replace('_',' '),' — '+s.why if s.why else ''))
            if s.macro:
                tip.append('macro: '+s.macro)
            box.setItemData(k+1,'\n'.join(tip),Qt.ToolTipRole)
        where=scanlistmod.scan_where(self.seriesList)
        self.seriesWhere=where          # scan -> (series, role, kind): the tools' availability uses it
        box.setCurrentIndex(0)
        box.setEnabled(bool(self.seriesList))
        box.blockSignals(False)
        for row,line in enumerate(self.scanlines):
            item=self.ui.scanListWidget.item(row)
            try:
                num=int(line.split()[1])
            except (IndexError,ValueError):
                continue
            item.setToolTip(scanlistmod.row_tip(num,where))
            if num in where:
                c=self.SERIES_TINT.get(where[num][2])
                if c:
                    item.setBackground(QBrush(QColor(c[0],c[1],c[2],40)))

    def eventFilter(self,obj,event):
        """A mouse press, mouse release or key press in the scan list is the
        user's own selection: only then is it widened to whole series
        (expandToSeries). #712: the release counts too, since a plain click on
        a scan that is already selected changes the selection only when the
        button is released."""
        from PyQt5.QtCore import QEvent
        if (hasattr(self,'ui') and event.type()==QEvent.KeyPress and hasattr(self,'pilFrames')
                and obj is self.pilFrames.glw and self.pilMovieKey(event)):
            return True                      # the movie's keys (F69, owner Q7), before pyqtgraph's
        lw=getattr(self.ui,'scanListWidget',None) if hasattr(self,'ui') else None
        if lw is not None and obj in (lw,lw.viewport()) and event.type() in (QEvent.MouseButtonPress,
                                                                             QEvent.MouseButtonRelease,
                                                                             QEvent.KeyPress):
            self.seriesUserAction=True
            self.seriesUserCtrl=bool(event.modifiers() & Qt.ControlModifier)
            QTimer.singleShot(0,self.endSeriesUserAction)
        return super().eventFilter(obj,event)

    def endSeriesUserAction(self):
        self.seriesUserAction=False
        try:
            self.scanSelectionBefore=set(self.selectedScanNumbersInList())
        except RuntimeError:
            pass

    def selectedScanNumbersInList(self):
        out=[]
        for it in self.ui.scanListWidget.selectedItems():
            try:
                out.append(itemScan(it))
            except (IndexError,ValueError):
                pass
        return out

    def expandToSeries(self):
        """With "Whole series" on, a scan the user has just added to the
        selection brings the other data scans of its series (one selection,
        signals blocked); scans removed with Ctrl stay removed. #712: without
        Ctrl, a click or key chooses its scans afresh, so a click on a scan of
        the series already selected keeps the series (it took that scan alone,
        as it was not new)."""
        now=set(self.selectedScanNumbersInList())
        before=getattr(self,'scanSelectionBefore',set())
        self.scanSelectionBefore=now
        box=getattr(self,'seriesWholeCheckBox',None)
        if box is None or not box.isChecked() or not getattr(self,'seriesUserAction',False):
            return
        extra=scanlistmod.widen_to_series(now,before,getattr(self,'seriesUserCtrl',False),getattr(self,'seriesList',[]))
        if not extra:
            return
        lw=self.ui.scanListWidget
        lw.blockSignals(True)
        for n in sorted(extra):
            r=self.scanRow(n)
            if r is not None:
                lw.item(r).setSelected(True)
        lw.blockSignals(False)
        self.scanSelectionBefore=now|extra

    # ---- live updates (F1-F5, L1-L4; owner, 2026-11-22) ----

    def setupLive(self):
        """A "Live" box beside "Update Specfile": the SPEC file is watched and,
        when it grows, read again (L1); results saved from a series that
        changed are remade from their recipes and saved as new versions
        (L2); a selection that was a whole series follows it (L3); live mode
        ends when the followed series says it is complete (L4)."""
        from PyQt5.QtWidgets import QCheckBox
        box=QCheckBox('Live',self)
        box.setObjectName('liveCheckBox')
        addendumtip.tip(box,'Watch the data while they are being written: every %g s, read what is new.' % self.liveInterval(),
                        'main.live')
        box.toggled.connect(self.liveToggled)
        # #434 (the owner, 2026-12-03: "shouldn't 'Live' be enabled by default? If it works then it should"): on
        # when a file opens, unless the user unticked it last time (a click is remembered; live mode stopping
        # by itself at the end of a series is not)
        box.clicked.connect(lambda on:self.setPreference('live_on_open',bool(on)))
        btn=self.ui.speUpSpeFilePushButton
        lay=btn.parentWidget().layout()
        idx=lay.indexOf(btn)
        inner=None
        if idx<0:
            for k in range(lay.count()):
                it=lay.itemAt(k)
                if it.layout() is not None and it.layout().indexOf(btn)>=0:
                    inner=it.layout()
                    break
        target=inner if inner is not None else lay
        from PyQt5.QtWidgets import QHBoxLayout
        if hasattr(target,'insertLayout') and not isinstance(target,QHBoxLayout):
            row=QHBoxLayout()
            pos=target.indexOf(btn)
            target.removeWidget(btn)
            row.addWidget(btn,1)
            row.addWidget(box)
            target.insertLayout(max(pos,0),row)
        else:
            target.insertWidget(target.indexOf(btn)+1,box)
        self.liveCheckBox=box
        self.liveTimer=QTimer(self)
        self.liveTimer.timeout.connect(self.liveTick)
        self.liveStamp=None
        self.remakeJobs=[]
        self.remakePool=None
        self.remakeTimer=QTimer(self)
        self.remakeTimer.timeout.connect(self.collectRemakes)

    def liveAtOpen(self):
        """#434: a SPEC file just opened is watched (Live ticked) unless the preference 'live_on_open' is off (the
        user unticked Live). Already on: it watches the new file from now. LSS_READER_LIVE_AT_OPEN=0 never ticks it
        (#439: the test session, where every opened file would start a timer; its own tests turn it on)."""
        box=getattr(self,'liveCheckBox',None)
        if box is None or not getattr(self,'specFileName',None):
            return
        if box.isChecked():
            self.liveStamp=self.fileStamp()       # the new file, as it is now (not the old file's stamp)
        elif bool(self.prefs.get('live_on_open',True)) and os.environ.get('LSS_READER_LIVE_AT_OPEN','1')!='0':
            box.setChecked(True)

    def liveInterval(self):
        try:
            return max(float(self.prefs.get('live_interval_s',5.0)),0.2)
        except (TypeError,ValueError):
            return 5.0

    def liveOn(self):
        box=getattr(self,'liveCheckBox',None)
        return bool(box is not None and box.isChecked())

    def liveToggled(self,on):
        if on:
            if not getattr(self,'specFileName',None):
                self.liveCheckBox.setChecked(False)
                self.messageBox('Open a SPEC file first.')
                return
            self.liveStamp=self.fileStamp()
            self.liveTimer.start(int(self.liveInterval()*1000))
            self.ui.statusBar.showMessage('Live: watching %s' % os.path.basename(self.specFileName),5000)
        else:
            self.liveTimer.stop()

    def fileStamp(self):
        """What live mode watches (owner, 2026-11-22: every new Pilatus image or
        Vortex spectrum, not only new SPEC lines): the SPEC file, the Pilatus
        folder (a new image changes it) and the MCA file of the last scan (it
        grows by one block per spectrum)."""
        try:
            st=os.stat(self.specFileName)
        except (OSError,TypeError):
            return None
        stamp=[st.st_size,st.st_mtime_ns]
        dirs=list((getattr(self,'pilDirs',None) or {}).values()) or [getattr(self,'pilDir',None)]
        for d in dirs+[getattr(self,'mcaDir',None)]:       # every image folder (F17), then the MCA folder
            try:
                stamp.append(os.stat(d).st_mtime_ns if d else None)
            except OSError:
                stamp.append(None)
        nums=self.specData.get('ScanNums',[]) if isinstance(getattr(self,'specData',None),dict) else []
        par=getattr(self,'specPar',{}) or {}
        vortex=[n for n in nums if par.get(n,{}).get('Detector')=='Vortex']
        mca=self.mcaFilePath(vortex[-1]) if vortex else None          # the latest fluorescence scan's file
        try:
            stamp.append(os.stat(mca).st_size if mca else None)
        except OSError:
            stamp.append(None)
        return tuple(stamp)

    def mcaFilePath(self,scan):
        head=getattr(self,'mcafhead',None)
        return head+str(scan)+getattr(self,'mcaftail','_mca') if head else None

    def dataCounts(self,points,defer=False,pending=None):
        """{scan: frames or spectra on disk}: a Pilatus scan counts the images
        written (one listing of the folder), a fluorescence scan the spectra
        in its MCA file (re-read only when the file's size changed); neither
        more than the SPEC points, which carry each point's Qz and monitor
        (a spectrum-only scan, getandsave_mca, has no SPEC points: its
        spectra). Other scans: their SPEC points. Live mode and the stale
        check compare these, so a frame or spectrum written after its SPEC
        line still counts as new data.

        #828 (b): a fluorescence scan's count can be unknown, None (never 0): when its MCA file is being counted by
        the opening's count job (mcaCountStart) still under way, or, with ``defer``, when its file has no count of
        its present size in the cache (the opening: the file is left to that job, not read here). The unknown
        scans' MCA paths go into the dict ``pending`` when one is given, each with its size as stat'ed here (None
        for a file the job already counts). Without ``defer`` and with no job under way, the count is the
        synchronous one, as before. A file of the job's that the window counted itself meanwhile (the job's
        ``own``: a save whose wait was cancelled, scanPointsKnown with ``scans``; m04a d2) is counted as any other
        file is, from the cache while its size is the one counted and read again here once it grew, so a live tick
        or the job's landing never makes its scan unknown again."""
        import re
        out=dict(points)
        par=getattr(self,'specPar',{}) or {}
        pil={n for n in out if par.get(n,{}).get('Detector')=='Pilatus'}
        if pil and getattr(self,'pilDir',None):
            base=re.escape(os.path.basename(self.specFileName))
            pat=re.compile(r'^%s_SCAN-(\d+)_\d+\.' % base)
            by={}
            for n in pil:                                     # each scan's own folder (F17)
                by.setdefault(self.pilScanDir(n),[]).append(n)
            for folder,scans in by.items():
                try:
                    names=os.listdir(folder)
                except OSError:
                    names=[]
                have={}
                for nm in names:
                    m=pat.match(nm)
                    if m:
                        k=int(m.group(1))
                        have[k]=have.get(k,0)+1
                for n in scans:
                    out[n]=min(out[n],have.get(n,0))
        cache=getattr(self,'mcaCountCache',None)
        if cache is None:
            cache=self.mcaCountCache={}
        job=getattr(self,'mcaCount',None)
        busy=(job['paths'].difference(job.get('own',())) if job is not None and self.mcaCountCurrent(job)
              else frozenset())
        for n in [n for n in out if par.get(n,{}).get('Detector')=='Vortex']:
            path=self.mcaFilePath(n)
            if path in busy:                                  # #828 (b): the job counts it; unknown until it lands
                out[n]=None
                if pending is not None:
                    pending.setdefault(path,None)
                continue
            try:
                size=os.stat(path).st_size if path else None
            except OSError:
                size=None
            if size is None:
                out[n]=0 if out[n] else out[n]
                continue
            if cache.get(path,(None,))[0]!=size:
                if defer:                                     # #828 (b): left to the count job, not read here
                    out[n]=None
                    if pending is not None:
                        pending[path]=size                    # its size now: the landing tells growth since
                    continue
                with heartbeat.section('Series: countSpectra (an MCA file read)'):
                    cache[path]=(size,self.countSpectra(path))
            k=cache[path][1]
            out[n]=k if not out[n] else min(out[n],k)
        return out

    @staticmethod
    def countSpectra(path):
        """Spectra in an MCA file: one '#S' block each (a multi-element file
        holds one block per element and point: its distinct 'Point:' values).
        #828: counted at the byte level, the same count as the line-by-line
        read it replaces (lss_core.mcafiles.count_spectra)."""
        return mcafiles.count_spectra(path)

    # #828 (b): the spectra in every fluorescence scan's MCA file were counted at the opening on the window's thread
    # (updateSeries -> dataCounts -> countSpectra), and on the beamline's network share reading every MCA file the
    # first time froze the window for about 9.5 s. The opening now leaves the files with no count in the cache to a
    # job (mcaCountStart: procjob.count_spectra_paths, by procjob.start: in a worker process when worker processes are
    # on, else on a thread), as #743 step 4 reads the Experiment ahead (specWarmStart), and the window takes the result
    # when it is done (mcaCountPoll, every MCA_COUNT_POLL_MS). Until then those scans' counts are unknown: None in
    # scanPoints, never a number, and every reader says so (scanPointsPending): the stale check is not made (run again
    # when the counts land: a stale mark is never set nor cleared from an unknown count), a live tick sees no scan
    # grown from one and does not count the job's files itself, and the paths that need the counts (the save,
    # remakeStale; the latter only once they are known) wait for them (scanPointsKnown). Cancel on the save's wait
    # (m04a d2, the owner's choice of 2026-12-20; the automatic save at the close too) counts on the window's thread
    # only the files of the series being saved and keeps the job, which counts the rest and lands as before; the files
    # the window counted are the job's ``own``, counted from then on as files not in the job (by the cache and their
    # size), so neither a tick nor the landing makes their scans unknown again; a caller that names no scans (no
    # caller in the window: a script's fallback) counts every file and drops the job. A job whose generation is not
    # the current one (another file opened, the same file opened again, the window closed) or whose path is not the
    # open file's is dropped, its process ended: its counts never land. The opening defers only when worker processes
    # are on (mcaCountDefers): with them off (the test suite, or Preferences) it counts on the window's thread as
    # before, so that every count is known when the opening returns and no caller or test reading scanPoints after it
    # depends on a thread's timing (the cost: with worker processes off, the opening still waits for the count); the
    # window's attribute mcaCountDefer (True/False) overrides that. No status-bar line: it is not a task of the user's.
    MCA_COUNT_POLL_MS=30            # ms between two looks for the count job's result
    MCA_COUNT_LABEL='MCA files: spectra counted'

    def mcaCountDefers(self):
        """Whether the opening leaves the MCA files' counts to a job (dataCounts' ``defer``): the window's
        ``mcaCountDefer`` when it is set (True or False), else whether worker processes are on (procpool's state)."""
        force=getattr(self,'mcaCountDefer',None)
        if force is not None:
            return bool(force)
        from lss_core import procpool
        return procpool.state()!='off'

    def scanPointsPending(self):
        """The scans whose count is unknown (None in scanPoints): their MCA file is being counted by the opening's
        job (#828 (b))."""
        return {n for n,v in (getattr(self,'scanPoints',None) or {}).items() if v is None}

    def mcaCountStart(self,paths,points=None):
        """Count the spectra of MCA files ``paths`` in a job (procjob.count_spectra_paths): in a worker process of
        its own when worker processes are on, else on a thread; no status-bar line. A job of the open file already
        counting all of them is kept; otherwise the one under way, if any, is dropped and one job counts them all.
        ``paths``: a set, or a dict {path: its size when the window stat'ed it (dataCounts), or None}. The job keeps
        those sizes and ``points`` (the SPEC points then) as the baseline its landing compares against with Live on
        (mcaCountLand)."""
        sizes=dict(paths) if isinstance(paths,dict) else dict.fromkeys(paths)
        paths=set(sizes)
        if not paths:
            return
        job=getattr(self,'mcaCount',None)
        if job is not None and self.mcaCountCurrent(job) and paths<=job['paths']:
            return
        points0=dict(points or {})
        if job is not None and self.mcaCountCurrent(job):        # one job for all: the first baseline kept
            sizes={p:(job['sizes'].get(p) if job['sizes'].get(p) is not None else s) for p,s in sizes.items()}
            points0.update(job['points0'])
        self.mcaCountDrop()
        spec=os.path.abspath(self.specFileName)
        order=sorted(paths)
        task=procjob.start(procjob.count_spectra_paths,(order,),label=self.MCA_COUNT_LABEL,
                           progress=progressmod.Progress(self.MCA_COUNT_LABEL,track=False))
        self.mcaCount=dict(gen=self.mcaCountGen,spec=spec,paths=frozenset(order),task=task,sizes=sizes,
                           points0=points0,own=set())        # own: its files the window counted (scanPointsKnown)
        timer=getattr(self,'mcaCountTimer',None)
        if timer is None:
            timer=self.mcaCountTimer=QTimer(self)
            timer.timeout.connect(self.mcaCountPoll)
        timer.start(self.MCA_COUNT_POLL_MS)

    def mcaCountDrop(self):
        """Drop the count job under way, if any: the generation moves on so that its result never lands, and its
        timer stops. A process still counting is ended (ProcessTask.kill); a thread is cancelled (it stops at its
        next file)."""
        self.mcaCountGen=getattr(self,'mcaCountGen',0)+1
        job=getattr(self,'mcaCount',None)
        self.mcaCount=None
        timer=getattr(self,'mcaCountTimer',None)
        if timer is not None:
            try:
                timer.stop()
            except RuntimeError:            # the window is being deleted
                pass
        t=job['task'] if job is not None else None
        if t is not None and not t.done:
            (t.kill if hasattr(t,'kill') else t.cancel)()

    def mcaCountCurrent(self,job):
        """Whether count job ``job`` still belongs to the open file: its generation the current one and its path the
        open file's."""
        name=getattr(self,'specFileName',None)
        return (job.get('gen')==getattr(self,'mcaCountGen',None) and bool(name)
                and os.path.abspath(name)==job['spec'])

    def mcaCountTake(self,wait=False,check=True):
        """The count job's result landed (mcaCountLand) once it is done, when it is still current (mcaCountCurrent);
        else dropped, before any wait. ``wait``: when it is current but not done, wait for it (scanPointsKnown).
        ``check``: the stale check made when the counts land. True when landed."""
        job=getattr(self,'mcaCount',None)
        if job is None:
            return False
        if not self.mcaCountCurrent(job):
            self.mcaCountDrop()
            return False
        task=job['task']
        if not task.done:
            if not wait:
                return False
            task.wait()
        self.mcaCountDrop()
        try:
            with heartbeat.section('Series: MCA spectra counts landed (the job\'s result taken)'):
                self.mcaCountLand(task,check,job)
        except Exception:                   # noqa: BLE001 (review L4: the next caller that needs them counts them)
            self.log.exception('the MCA spectra counts of %s could not be landed',job['spec'])
            return False
        return True

    def mcaCountsOnDemand(self):
        """Counts still unknown with no current job to bring them (it failed, was dropped, or its landing failed:
        review L4) counted here, on the window's thread, as before #828 (b). True when every count is known; False
        while a current job is under way (its landing brings them)."""
        if not self.scanPointsPending():
            return True
        job=getattr(self,'mcaCount',None)
        if job is not None and self.mcaCountCurrent(job):
            return False
        self.mcaCountDrop()
        self.scanPoints=self.dataCounts(self._scanPointsFrom)
        return True

    def mcaCountLand(self,task,check=True,job=None):
        """The count job's {path: (size, spectra)} into the count cache (a file the window counted itself meanwhile,
        the job's ``own``, keeps the window's entry where it is the larger size: m04a d2), then the unknown counts
        made known.
        Live off: scanPoints counted again from the cache (dataCounts: the files stat'ed, and only one that grew
        since the job counted it read again here), the same counts as the synchronous path.
        Live on (review M2): each unknown scan takes the count the opening would have given, as near as can be told:
        the job's count, no more than the scan's SPEC points when the job started (``job['points0']``), and the
        next live tick is made to look (liveStamp reset). That tick counts again and sees as grown what grew since:
        SPEC points gained while the job ran, and spectra written after the job read the file. Spectra written
        between the opening and the job's read are seen by the size: the job stats each file before counting it,
        and a size other than the one the opening stat'ed (``job['sizes']``) puts the scan in ``mcaCountGrew``,
        which the next liveRead reports as grown once (the count at the opening is not known: a file whose spectra
        were already ahead of its SPEC points is then reported grown too, a redraw more than needed).
        A job that failed: counted here, as before. Then the stale check (``check``), not made while they were
        unknown."""
        cache=getattr(self,'mcaCountCache',None)
        if cache is None:
            cache=self.mcaCountCache={}
        got=task.result if task.error is None and isinstance(task.result,dict) else None
        if got is None:
            self.log.info('the MCA spectra count of %s failed; counted here',self.specFileName,exc_info=task.error)
        else:
            # m04a d2: a file the window counted itself (the job's ``own``) keeps the window's entry where it is of a
            # larger size than the job's (the file grew after the job read it): newer, and not read here again
            own=(job or {}).get('own') or ()
            cache.update({p:v for p,v in got.items()
                          if not (p in own and p in cache and cache[p][0] is not None and v[0] is not None
                                  and cache[p][0]>v[0])})
        points=getattr(self,'_scanPointsFrom',None)
        if points is None:
            return
        now=None
        grew=set()
        if got is not None and self.liveOn():
            points0=(job or {}).get('points0') or {}
            sizes0=(job or {}).get('sizes') or {}
            now=dict(getattr(self,'scanPoints',None) or {})
            for n in [n for n,v in now.items() if v is None]:
                path=self.mcaFilePath(n)
                if path not in got:             # (a file the job could not stat: counted here as always)
                    now=None
                    break
                size,k=got[path]
                spec0=points0.get(n,points.get(n))
                now[n]=k if not spec0 else min(spec0,k)      # as dataCounts, with the SPEC points then
                if sizes0.get(path) is not None and size!=sizes0[path]:
                    grew.add(n)                 # spectra written before the job read the file
        if now is not None:
            self.scanPoints=now
            # (with any growth told by the window's own count of a file of the job's that no tick has reported yet:
            # scanPointsKnown with scans, m04a d2)
            self.mcaCountGrew=grew|(getattr(self,'mcaCountGrew',None) or set())
            self.liveStamp=None                 # the next tick looks again: what grew meanwhile is seen to grow
        else:
            self.scanPoints=self.dataCounts(points)
        if check:
            self.checkStaleResults()

    def mcaCountPoll(self):
        """The count job's timer: its result landed once it is done (mcaCountTake); the timer stops when none is
        left. Not in the middle of a read or a fit (waitForTask's event loop, #398, as liveTick): the landing's stale
        check writes the workbook and, with Live on, starts remakes; the timer keeps looking and lands it after."""
        job=getattr(self,'mcaCount',None)
        if job is None or not self.mcaCountCurrent(job):
            self.mcaCountDrop()
            return
        if getattr(self,'waitingForTask',0):
            return
        if job['task'].done:
            self.mcaCountTake()

    def mcaCountStaleCheckLater(self):
        """The stale check of counts landed by a caller that waited for them (scanPointsKnown), once that caller's turn
        is over and not in the middle of a read or a fit (waitForTask's event loop: tried again after it)."""
        if getattr(self,'waitingForTask',0):
            QTimer.singleShot(self.MCA_COUNT_POLL_MS,self.mcaCountStaleCheckLater)
            return
        self.checkStaleResults()

    def scanPointsKnown(self,scans=None):
        """scanPoints with the counts known, for the paths that need them (the save's series points, remakeStale):
        the count job under way is waited for as the window waits for its other work (mcaCountWait: waitForTask,
        events handled, a busy bar in the status bar) and landed here (its stale check made once this turn is over:
        the caller may be writing the workbook). None when no file was read. A SPEC file named during the wait is
        opened after the save (mcaCountOpenAfterSave); should the open file still change during the wait some other
        way, this raises RuntimeError (the caller's counts would be of the other file).

        ``scans`` (m04a d2, the owner's choice of 2026-12-20): the scans whose counts the caller reads (seriesScansOf:
        the saved series'). Both of the window's callers pass them: saveToWorkbook (every save, the automatic one at
        the close too) and remakeStale (which checkStaleResults calls only once every count is known, so it never
        waits). When none of them is unknown there is no wait. When the wait ends with the job still under way
        (Cancel, or another file named: mcaCountOpenAfterSave), only those scans' unknown counts are made here, on
        the window's thread (mcaCountsHere), and the job is kept: it counts the rest in the background and lands as
        it would have without Cancel. The counts are the same either way (countSpectra and the job both count with
        mcafiles.count_spectra). The dict returned may then hold None for scans outside ``scans``, never for one of
        them.

        Without ``scans`` (the fallback for a caller that names none, such as a script; no caller in the window)
        every count is made known: a count still unknown with no job left (a job dropped, or the wait cancelled: the
        job is then dropped) is counted here, every file, as before d2."""
        if getattr(self,'scanPoints',None) is None:
            return None
        want=None if scans is None else {int(n) for n in scans}
        if want is not None and not (want&self.scanPointsPending()):
            return self.scanPoints           # every count the caller reads is known: no wait (the job goes on)
        if getattr(self,'mcaCount',None) is not None:
            spec=os.path.abspath(self.specFileName)
            self.mcaCountWait()
            if os.path.abspath(self.specFileName)!=spec:
                raise RuntimeError('another SPEC file was opened while waiting for the MCA spectra counts')
            if self.mcaCountTake(check=False):
                QTimer.singleShot(0,self.mcaCountStaleCheckLater)
        if self.scanPointsPending():
            job=getattr(self,'mcaCount',None)
            if want is not None and job is not None and self.mcaCountCurrent(job):
                self.mcaCountsHere(want,job)  # (a wait cancelled, the job under way: the caller's scans only)
            else:                            # (no job left, or a wait cancelled with no scans named: as before)
                self.mcaCountDrop()
                self.mcaCountsOnDemand()
        return self.scanPoints

    def mcaCountsHere(self,scans,job):
        """m04a d2: the unknown counts among ``scans`` made on the window's thread while count job ``job`` goes on
        (scanPointsKnown, its wait cancelled). Their MCA files go into the job's ``own``, so that dataCounts counts
        them from then on as files not in the job (a live tick or the landing never makes them unknown again), and
        they are counted by dataCounts itself: each file's (size, count) into the count cache, the scan's count the
        spectra, no more than its SPEC points. With Live on, the rule of the job's landing (mcaCountLand, review M2):
        no more than the scan's SPEC points when the job started (``job['points0']``), and a scan whose SPEC points
        or file size (against ``job['sizes']``, the opening's stat) moved since goes into ``mcaCountGrew``, so the
        next tick counts again and sees it grown."""
        want=sorted(n for n in self.scanPointsPending() if n in scans)
        if not want:
            return
        files={n:self.mcaFilePath(n) for n in want}
        job['own'].update(p for p in files.values() if p in job['paths'])
        points=self._scanPointsFrom
        live=self.liveOn()
        points0=(job.get('points0') or {}) if live else {}
        upto={n:points0.get(n,points.get(n)) for n in want}  # Live on: the SPEC points when the job started
        now=dict(self.scanPoints)
        now.update(self.dataCounts(upto))
        self.scanPoints=now
        if live:
            cache=getattr(self,'mcaCountCache',None) or {}
            sizes0=job.get('sizes') or {}
            grew={n for n,p in files.items()
                  if upto[n]!=points.get(n)
                  or (sizes0.get(p) is not None and p in cache and cache[p][0]!=sizes0[p])}
            if grew:
                self.mcaCountGrew=grew|(getattr(self,'mcaCountGrew',None) or set())

    def seriesScansOf(self,scans):
        """``scans`` with every scan of each series (seriesAll) that holds one of them: the scans whose counts a save
        of results on ``scans`` reads (workbook.series_for: the series the most of them belong to, its scans'
        points), passed to scanPointsKnown."""
        want={int(n) for n in scans}
        out=set(want)
        for s in getattr(self,'seriesAll',None) or []:
            if want&set(s.data_scans):
                out|=set(s.data_scans)
        return out

    MCA_COUNT_WAIT_LABEL='MCA files: waiting for the spectra count'

    def mcaCountWait(self):
        """Wait for the current count job, if it is under way, through waitForTask (events handled every 20 ms, a
        busy bar and its Cancel in the status bar), as the window waits for its other work. The landing's timer does
        not land it meanwhile (mcaCountPoll: not inside waitForTask), so the caller takes the result itself. Cancel
        ends the wait only: the job goes on, and the caller decides. scanPointsKnown (m04a d2) then counts here only
        the files of the scans its caller named (the saved series': every save names them, the automatic one at the
        close too) and keeps the job, which lands the rest later; a caller that names none (no caller in the window:
        the fallback for a script) counts every file here and drops the job, as before d2."""
        job=getattr(self,'mcaCount',None)
        if job is None or not self.mcaCountCurrent(job) or job['task'].done:
            return
        task=job['task']

        def waiting(progress):
            while not task.wait(0.05):
                progress.check()            # Cancel in the status bar: the wait ends (Cancelled), the job does not
        waiter=progressmod.BackgroundTask(waiting,label=self.MCA_COUNT_WAIT_LABEL,name='lss-mca-count-wait')
        waiters=self.__dict__.setdefault('mcaCountWaiters',[])
        waiters.append(waiter)              # (openSpecFileNamed ends the wait when another file is to be opened)
        try:
            self.waitForTask(waiter)
        finally:
            waiters.remove(waiter)

    def mcaCountOpenAfterSave(self,fname):
        """Another SPEC file named while a save waits for the open file's MCA counts (mcaCountWait): opening it now,
        inside the wait's event loop, would clear the open file's results under the save and the save would refuse
        (its counts would be of the other file). Instead the wait is ended as Cancel ends it: the save counts the
        open file's files of its series itself (scanPointsKnown with scans, m04a d2), on the window's thread, and is
        written; the other file is opened once that is over (mcaCountOpenLater: after the save's turn
        and outside any wait for a task), which drops the open file's job. The last file named wins."""
        self.mcaCountOpenAfter=fname
        self.ui.statusBar.showMessage('Opening %s once the save under way is written' % paths.base(fname),8000)
        for waiter in list(getattr(self,'mcaCountWaiters',None) or []):
            waiter.cancel()
        QTimer.singleShot(0,self.mcaCountOpenLater)

    def mcaCountOpenLater(self):
        """The file named during a save's wait (mcaCountOpenAfterSave) opened, once no save waits for counts and
        not in the middle of a read or a fit (waitForTask's event loop: tried again after it)."""
        if getattr(self,'mcaCountWaiters',None) or getattr(self,'waitingForTask',0):
            QTimer.singleShot(self.MCA_COUNT_POLL_MS,self.mcaCountOpenLater)
            return
        fname=getattr(self,'mcaCountOpenAfter',None)
        self.mcaCountOpenAfter=None
        if fname is not None:
            self.openSpecFileNamed(fname)

    def liveTick(self):
        """L1: the file grew: read it again, keep the selection (L3), stop at the end (L4)."""
        if getattr(self,'waitingForTask',0):     # #398: not in the middle of a read or a fit; the next tick does it
            return
        stamp=self.fileStamp()
        if stamp is None or stamp==self.liveStamp:
            return
        self.liveStamp=stamp
        self.liveUpdate()

    def updateSpecFile(self):
        """"Update Specfile": the scans the file gained, read without resetting
        the window (liveUpdate), the same as one step of live mode; a file not
        read yet is read in full."""
        if not getattr(self,'specFileName',None) or not self.specData.get('ScanNums'):
            self.readSpecFile()
            return
        self.liveUpdate()

    def liveRead(self):
        """Read what the SPEC file gained since the last read without
        resetting the window (owner, 2026-11-22: "updates shouldn't feel
        like a reset or clunky"): no clearing, no progress dialog; rows of
        new scans are added and the re-read last scan's row is updated in
        place, so the selection stays. Returns (new scans, scans that
        gained points)."""
        old_nums=set(self.specData.get('ScanNums',[]))
        old_pts=dict(getattr(self,'scanPoints',{}) or {})
        r=specread(self.specFileName,startLineNum=self.startLineNum,endScanNum=self.endScanNum,beamline=self.beamline,
                   data=self.specData,par=self.specPar,progress=None)
        self.specRead=r
        self.startLineNum=r.endLineNum
        self.specData,self.specPar=r.Data,r.Par
        self.endScanNum=self.specData['NumOfScans']
        scannums=sorted(set(self.specData.get('ScanNums',[])))
        lines=[self.specData[i]['ScanLine'] for i in scannums]
        lw=self.ui.scanListWidget
        lw.blockSignals(True)
        for row,line in enumerate(lines):
            if row<lw.count():
                if lw.item(row).text()!=line:
                    lw.item(row).setText(line)
            else:
                lw.addItem(line)
        lw.blockSignals(False)
        self.scanlines=lines
        new=[n for n in scannums if n not in old_nums]
        dets={self.specPar[n].get('Detector') for n in new}
        if 'Pilatus' in dets and hasattr(self,'pilfhead'):
            self.resolvePilatusFolders(new)       # a 1M scan arriving live: its folder (F17)
        if ('Pilatus' in dets and not hasattr(self,'pilfhead')) or ('Vortex' in dets and not hasattr(self,'mcafhead')):
            # a detector this file had not used yet: its folder is looked up the usual way
            self.startLineNum,self.endScanNum=0,0
            self.specData,self.specPar={},{}
            self.readSpecFile()
            return new,[]
        self.updateSeries(live=True)                 # #493: only what changed since the last tick
        # #828 (b): a count unknown before or now (its MCA file in the opening's count job) is no growth either way;
        # a scan whose MCA file grew before the job read it (mcaCountLand) is reported grown once
        grew=self.__dict__.pop('mcaCountGrew',None) or set()
        grown=[n for n in scannums if self.scanPoints.get(n) is not None and
               ((old_pts.get(n) is not None and self.scanPoints[n]>old_pts[n]) or n in grew)]
        self.checkStaleResults()
        if (new or grown) and self.timelineOnShow():
            # F83: the timeline on show follows the growing file; #477: once this tick is over (its reading runs on a
            # worker, and the window handles events meanwhile: not in the middle of this update)
            QTimer.singleShot(0,self.updateTimeline)
        return new,grown

    def liveUpdate(self):
        """One live update: read the new data (liveRead); when the scans being
        looked at changed or the followed series grew, redraw them while
        keeping the tab, the plot's axis choices and the frame selection;
        otherwise leave the window as it is (L1, L3, L4)."""
        before=sorted(int(n) for n in getattr(self,'selectedScanNums',[]))
        followed=next((s for s in getattr(self,'seriesAll',[]) if before and sorted(s.data_scans)==before),None)
        tab=self.ui.PlotWidget.currentIndex()
        combos=[(c,c.currentText()) for c in (self.ui.spXComboBox,self.ui.spYComboBox,self.ui.spY2ComboBox,
                                              self.ui.spNComboBox)]
        il=self.ui.imageListWidget
        frames=[it.text() for it in il.selectedItems()]
        all_frames=il.count()>0 and len(frames)==il.count()
        gid_shown=getattr(self,'pilGIDshow',0)==1 and getattr(self,'pilGIDData',None) is not None
        new,grown=self.liveRead()
        now=None
        if followed is not None:
            now=next((s for s in self.seriesAll if s.id==followed.id),None) or \
                next((s for s in self.seriesAll if followed.data_scans[0] in s.data_scans),None)
        want=sorted(now.data_scans) if now is not None else before
        touched=set(want)!=set(before) or bool(set(want)&(set(new)|set(grown)))
        if touched and want:
            lw=self.ui.scanListWidget
            lw.blockSignals(True)
            lw.clearSelection()
            for r in (self.scanRow(n) for n in want):
                if r is not None:
                    lw.item(r).setSelected(True)
            lw.blockSignals(False)
            self.seriesChosen=now
            self.scanSelectionBefore=set(want)
            self.scanListChanged()
            for c,text in combos:                       # the plot's axis choices, as they were
                k=c.findText(text)
                if text and k>=0 and c.currentText()!=text:
                    c.setCurrentIndex(k)
            self.ui.PlotWidget.setCurrentIndex(tab)
            if frames and il.count():
                counts=getattr(self,'scanPoints',{}) or {}
                rows_scan=list(getattr(self,'pilScanNum',[]))
                rows_frame=list(getattr(self,'pilFrameNum',[]))

                def written(k):            # the frame's image is on disk (a frame may be listed before it is)
                    if self.det!='Pilatus' or k>=len(rows_scan):
                        return True
                    c=counts.get(int(rows_scan[k]))          # (#828 (b): Pilatus counts are never unknown; None
                    return c is None or int(rows_frame[k])<c  # would be, as a scan not counted: written)
                il.blockSignals(True)
                for k in range(il.count()):
                    it=il.item(k)
                    it.setSelected((all_frames and written(k)) or (not all_frames and it.text() in frames))
                il.blockSignals(False)
                il.itemSelectionChanged.emit()
                self.flushPendingSelection()            # drawn now, so that the tab can be put back after it
            if gid_shown:                               # a GID map was on screen: it stays (a remake replaces it)
                self.pilGIDshow=1
                self.gidShowMap()
            self.ui.PlotWidget.setCurrentIndex(tab)
        if new or grown:
            self.ui.statusBar.showMessage('Live: %s%s' % ('new scans %s' % scanRanges(new) if new else '',
                ('%sscans %s grew' % ('; ' if new else '',scanRanges(grown))) if grown else ''),8000)
        # L4: a series with the macro's lines says when it is done (a guessed one cannot)
        if self.liveOn() and now is not None and not now.inferred and now.status in ('complete','aborted','partial'):
            self.liveCheckBox.setChecked(False)
            self.notify('Live updates stopped: series %s is %s.' % (now.id,now.status),title='Live',level='info')

    def remakeStale(self,wb,stale):
        """L2: results whose series changed are remade from their recipes on
        the series' scans now, with the user's point selection carried over
        (lss_core.live.carry_points), in a worker thread (owner,
        2026-11-22); collectRemakes saves them as new versions ('live') and
        marks the old rows superseded. One remake per recipe (a
        reflectivity's R and R/RF share one); a result already being remade
        is not queued again."""
        rows={r['id']:r for r in wb.results()}
        groups={}
        for rid in stale:
            r=rows.get(rid)
            if r is not None and rid not in self.remakesInFlight():
                groups.setdefault(r.get('recipe') or '',[]).append(r)
        left=[]
        todo=[]
        for recipe,members in groups.items():
            if not recipe:
                left+=[(r['id'],'no recipe') for r in members]
                continue
            if recipe.lstrip().startswith('#'):         # a note kept for the record, not a script (#570; the 'not scriptable yet' notes too)
                left+=[(r['id'],'not a script: %s' % recipe.lstrip()[1:].strip().splitlines()[0][:80]) for r in members]
                continue
            first=members[0]
            saved=[int(x) for x in str(first.get('series_scans') or first['scans']).split(',') if x.strip()]
            cur=next((s for s in self.seriesAll if s.id==first.get('series')),None) or \
                next((s for s in self.seriesAll if saved and saved[0] in s.data_scans),None)
            todo.append((recipe,members,first,saved,list(cur.data_scans if cur is not None else saved)))
        # #828 (b): the counts, once for every remake, of the scans they read (their series' and the saved scans').
        # checkStaleResults, the only caller, comes here only once every count is known, so this neither waits nor
        # counts; the scans are passed (m04a d2) so that a caller that came while counts were unknown would count
        # only these on Cancel, as the save does.
        known=(self.scanPointsKnown(self.seriesScansOf({n for t in todo for n in t[3]+t[4]}))
               if todo else None)
        for recipe,members,first,saved,scans in todo:
            job=dict(recipe=recipe,spec=self.specFileName,scans=scans,
                     then=workbookmod.scan_points_of(first),now=dict(known),series=list(self.seriesAll),
                     members=[(r['id'],r.get('label'),stale[r['id']]) for r in members],exp=self.remakeExperiment())
            job['progress']=progressmod.Progress('Remaking %d result%s' % (len(members),'' if len(members)==1 else 's'),
                                                 track=True)        # #398: a busy bar until it is done
            self.remakeJobs.append((self.remakeExecutor().submit(self.runRemakeTracked,job),job))
        if self.remakeJobs and not self.remakeTimer.isActive():
            self.remakeTimer.start(100)
        if left:
            self.notify('Live: out of date, not remade: %s' % '; '.join('%s (%s)' % l for l in left),
                        title='Live',level='info')

    def remakeExecutor(self):
        """The remakes' thread pool, made at the first remake: they are independent, and collectRemakes stores their
        results here. closeEvent shuts it down (endRemakePool)."""
        import concurrent.futures
        if getattr(self,'remakePool',None) is None:
            self.remakePool=concurrent.futures.ThreadPoolExecutor(max_workers=min(2,progressmod.workers()),
                                                                  thread_name_prefix='remake')
        return self.remakePool

    def endRemakePool(self):
        """The window closes: the remakes not yet started are dropped (their results would come to a closed window),
        one running ends on its own, and the pool's idle workers end with it, not with the window object (main man,
        2026-12-21)."""
        pool,self.remakePool=getattr(self,'remakePool',None),None
        if pool is not None:
            pool.shutdown(wait=False,cancel_futures=True)

    def remakeExperiment(self):
        """The window's Experiment for a remake (runRemake brings it up to
        date in the worker); None when it cannot be had here: the worker then
        reads the file itself, and reports what goes wrong as before."""
        try:
            return self.specExperiment()
        except Exception:
            self.log.info('remake: the window\'s Experiment of %s not at hand',self.specFileName,exc_info=True)
            return None

    def runRemakeTracked(self,job):
        """In the worker thread: runRemake, then its Progress finished (the status bar's busy bar ends)."""
        try:
            job['progress'].check()          # cancelled while it waited for a worker: not started
            return runRemake(job)
        finally:
            job['progress'].finish()

    def remakesInFlight(self):
        return {m[0] for _,job in getattr(self,'remakeJobs',[]) for m in job['members']}

    def collectRemakes(self,force=False):
        """In the window's thread: store the remakes that have finished. Not in the middle of a read or a fit
        (waitForTask; the remake timer comes back), unless ``force`` (finishRemakes)."""
        if getattr(self,'waitingForTask',0) and not force:
            return
        done=[(f,job) for f,job in self.remakeJobs if f.done()]
        if not done:
            return
        self.remakeJobs=[(f,job) for f,job in self.remakeJobs if not f.done()]
        if not self.remakeJobs:
            self.remakeTimer.stop()
        made,left,shown=[],[],[]
        try:
            wb=self.openWorkbook()
            for f,job in done:
                try:
                    kind,items,new_recipe,res=f.result()
                except Exception as e:
                    left+=[(rid,str(e)) for rid,_,_ in job['members']]
                    continue
                for rid,label,why in job['members']:
                    it=next((i for i in items if i.get('label')==label),None)
                    if it is None:       # a cut is saved as '<curve>, <direction> <range>' (#145)
                        it=next((i for i in items if label and i.get('label')
                                 and str(label).startswith(str(i['label'])+',')),None)
                    if it is None and len(items)==1:
                        it=items[0]
                    if it is None:
                        left.append((rid,'no matching part in the remade result'))
                        continue
                    it=dict(it,label=label or it.get('label',''))
                    it['series']=workbookmod.series_for(it.get('scans',[]),job['series'],job['now'])
                    nid=wb.add_result(kind,note='remade from %s: %s' % (rid,why),origin='live',recipe=new_recipe,**it)
                    wb.supersede(rid,nid)
                    made.append((rid,nid))
                    if getattr(self,'shownResults',{}).get(kind)==rid:
                        shown.append((kind,res,nid))
            if made:
                self.saveWorkbook(wb)
        except Exception as e:
            self.workbookCache=None
            self.notify('Live: could not store the remade results: %s' % e,title='Live')
            return
        for kind,res,nid in shown:            # the display showing the old result now shows the remade one
            try:
                self.showRemade(kind,res,nid)
            except Exception as e:
                self.log.info('remade %s not shown: %s',nid,e)
        if made or left:
            self.notify('Live: %s%s' % ('; '.join('%s remade as %s' % d for d in made),
                        ('; not remade: '+'; '.join('%s (%s)' % l for l in left)) if left else ''),
                        title='Live',level='info')

    def finishRemakes(self,timeout=120):
        """Wait for the remakes under way and store them (tests; closing)."""
        import concurrent.futures
        futures=[f for f,_ in getattr(self,'remakeJobs',[])]
        if futures:
            concurrent.futures.wait(futures,timeout=timeout)
        self.collectRemakes(force=True)

    def selectSeries(self,index):
        """Select the data scans of the chosen series as one action."""
        if index<=0 or index>len(self.seriesList):
            return
        s=self.seriesList[index-1]
        rows=[r for r in (self.scanRow(n) for n in s.data_scans) if r is not None]
        lw=self.ui.scanListWidget
        lw.blockSignals(True)
        lw.clearSelection()
        for r in rows:
            lw.item(r).setSelected(True)
        if rows:
            lw.scrollToItem(lw.item(rows[0]))
        lw.blockSignals(False)
        self.seriesChosen=s
        lw.itemSelectionChanged.emit()

    def syncSeriesBox(self):
        """Back to the placeholder when the selection is no longer the chosen series."""
        box=getattr(self,'seriesComboBox',None)
        s=getattr(self,'seriesChosen',None)
        if box is None or s is None:
            return
        chosen=sorted(itemScan(it) for it in self.ui.scanListWidget.selectedItems())
        if chosen!=sorted(s.data_scans):
            self.seriesChosen=None
            box.blockSignals(True)
            box.setCurrentIndex(0)
            box.blockSignals(False)

    def scanRow(self,scannum):
        """Row of scan number ``scannum`` in the scan list, or None.

        Scan numbers need not start at 1 or be consecutive (SPEC restarted,
        scans deleted), so the row is looked up, never computed as number-1.
        """
        for row,line in enumerate(self.scanlines):
            try:
                if int(line.split()[1])==int(scannum):
                    return row
            except (IndexError,ValueError):
                pass
        return None

    def scanListChanged(self):
        self.expandToSeries()
        self.forgetImageSelection()
        self.ui.statusBar.clearMessage()
        # "Select All" starts ticked with every new scan selection (the owner, 2026-11-30, #295): all the
        # frames or spectra of the scans are selected once they are listed (selectAllFramesOfNewScans)
        self.ui.imageSelectAllCheckBox.setCheckState(Qt.Checked)
        self.ui.imageListWidget.clear()
        # self.disconnect(self.ui.spXComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spXComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spYComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spYComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spY2ComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spY2ComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        # self.disconnect(self.ui.spNComboBox, SIGNAL('currentIndexChanged(int)'),self.updateSpecPlotData)
        self.ui.spNComboBox.currentIndexChanged.disconnect(self.updateSpecPlotData)
        self.selectedScans=self.ui.scanListWidget.selectedItems()
        #self.selectedScanNums=[self.ui.scanListWidget.row(items) for items in self.selectedScans]
        self.selectedScanNums=[itemScan(items) for items in self.selectedScans]
        self.updateToolAvailability()
        self.ui.scansLineEdit.setText(listText(self.selectedScanNums))
        if self.checkSameScans()==False or self.selectedScanNums==[]:
            self.messageBox('Error:: The scans are not identical or some scans have no data!!')
            # self.disconnect(self.ui.scanListWidget, SIGNAL('itemSelectionChanged()'),self.scanListChanged)
            self.ui.scanListWidget.itemSelectionChanged.disconnect(self.scanListChanged)
            for item in self.selectedScans:
                item.setSelected(False)
            self.ui.scanListWidget.itemSelectionChanged.connect(self.scanListChanged)
            self.ui.specPlotMplWidget.canvas.ax.clear()
            self.ui.specPlotMplWidget.canvas.draw()
            self.ui.spXComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
            self.ui.spYComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
            self.ui.spY2ComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
            self.ui.spNComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
        else:
            self.ui.spXComboBox.clear()
            self.ui.spYComboBox.clear()
            self.ui.spY2ComboBox.clear()
            self.ui.spNComboBox.clear()
            try:
                self.ui.spXComboBox.addItems(self.specData[self.selectedScanNums[0]]['ScanVar'])
                self.ui.spYComboBox.addItems(self.specData[self.selectedScanNums[0]]['ScanVar'])
                self.ui.spY2ComboBox.addItems(['None'])
                self.ui.spY2ComboBox.addItems(self.specData[self.selectedScanNums[0]]['ScanVar'])
                self.ui.spNComboBox.addItems(self.specData[self.selectedScanNums[0]]['ScanVar'])
                first=self.specData[self.selectedScanNums[0]]
                # an hklscan: the index that moves (the #S command, else the column that varies), not L whatever
                self.ui.spXComboBox.setCurrentIndex(scanaxes.default_x(first['ScanVar'],first,first.get('ScanLine','')))
                self.ui.spYComboBox.setCurrentIndex(len(self.specData[self.selectedScanNums[0]]['ScanVar'])-1)
                self.ui.spY2ComboBox.setCurrentIndex(0)
                cols=list(self.specData[self.selectedScanNums[0]]['ScanVar'])
                # normalised by Monc by default (owner, 2026-11-23: "all data is default normalized
                # by monc"); the column before the last only when the scan has no Monc (as before)
                if 'Monc' in cols:      # #292: per incident photon is a source of its own, after Monc
                    self.ui.spNComboBox.insertItem(cols.index('Monc')+1,self.MONC_PHOTONS)
                    self.ui.spNComboBox.setItemData(cols.index('Monc')+1,
                                                    addendumtip.text(self.PHOTON_TIP,'main.norm-photons'),
                                                    Qt.ToolTipRole)
                    self.ui.spNComboBox.setCurrentIndex(cols.index('Monc')+(1 if self.monitorPhotons else 0))
                else:
                    self.ui.spNComboBox.setCurrentIndex(len(cols)-2)

            except:   #for getandsave_mca, which doesn't have any 'ScanVar'
                pass
            self.defaultSpecNormalize()
            self.addTimeColumn()
            self.ui.spXComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
            self.ui.spYComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
            self.ui.spY2ComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
            self.ui.spNComboBox.currentIndexChanged.connect(self.updateSpecPlotData)
            self.absFacFromEnergy()
            if self.specPar[self.selectedScanNums[0]]['Detector']=='Vortex' and self.specData[self.selectedScanNums[0]]['ScanVar']=='Empty':
                # a fluorescence scan has no columns to plot; that is normal, not a warning
                self.ui.specPlotMplWidget.canvas.ax.clear()
                self.ui.specPlotMplWidget.canvas.draw()
            else:
                try:
                    self.updateSpecPlotData()
                except Exception:
                    self.log.exception('could not plot scan(s) %s',self.selectedScanNums)
                    self.messageBox('Warning:: The scan(s) are not regular Spec scan')
            if self.specPar[self.selectedScanNums[0]]['Detector']=='Vortex':
                self.updateMcaImageList()
                self.ui.imagesLabel.setText('Vortex:')
                self.ui.PlotWidget.setCurrentWidget(self.ui.specPlotTab)
            if self.specPar[self.selectedScanNums[0]]['Detector']=='Unsupported':
                self.messageBox('Bruker CCD images (.sfrm) are no longer supported by this reader.')
            if self.specPar[self.selectedScanNums[0]]['Detector']=='Pilatus':
                self.updatePilImageList()
                self.ui.PlotWidget.setCurrentWidget(self.ui.specPlotTab)
                self.ui.imagesLabel.setText('Pilatus:')
            self.selectAllFramesOfNewScans()
        self.ui.statusBar.showMessage('Done')

    def selectAllFramesOfNewScans(self):
        """With "Select All" ticked (the default for every new scan selection; the owner, 2026-11-30, #295),
        every frame or spectrum listed is selected as one action and read. A click on one frame unticks it,
        as before; the next scan selection ticks it again."""
        if self.ui.imageSelectAllCheckBox.checkState()==0 or self.ui.imageListWidget.count()==0:
            return
        self.selectAllImages()

    def scansClickedAgain(self,_index=None):
        """#712 (the owner, 2026-12-20: "Try selecting the scans again"): a click in the scan list that leaves the
        scan selection as it was, such as a click on the one scan already selected, selects every frame or spectrum
        of the scans again, as a new selection does (#295). Before, it changed nothing, and after a click on one
        frame or a stopped read (#592) Ref Patch reduced only the frames still selected. A click that changes the
        selection has already ticked "Select All" (scanListChanged), so it is left alone here."""
        box=self.ui.imageSelectAllCheckBox
        if box.checkState()!=0 or not self.selectedScanNums or self.ui.imageListWidget.count()==0:
            return
        if set(self.selectedScanNumbersInList())!=set(self.selectedScanNums):
            return
        box.setCheckState(Qt.Checked)
        self.selectAllFramesOfNewScans()
            
    def scanListInputChanged(self):
        if len(self.scanlines)==0:   # no scans listed: nothing to select
            self.messageBox('Please open a SPEC file first!')
            return
        # self.disconnect(self.ui.scanListWidget, SIGNAL('itemSelectionChanged()'),self.scanListChanged)
        self.ui.scanListWidget.itemSelectionChanged.disconnect(self.scanListChanged)
        try:
            self.selectedScans=self.ui.scanListWidget.selectedItems()
            self.selectedScanNums=[itemScan(items) for items in self.selectedScans]
            self.updateToolAvailability()
            try:    # deselect the currently selected numbers
                for item in self.selectedScans:
                    item.setSelected(False)
                self.selectedScanNums=[]
            except:
                self.selectedScanNums=[]
            inputscannumbers = str(self.ui.scansLineEdit.text()).split(',')
            for item in inputscannumbers:
                scan=list(map(int, item.split('-')))
                if len(scan)>1:
                    self.selectedScanNums=self.selectedScanNums+list(range(scan[0],scan[1]+1))
                else:
                    self.selectedScanNums=self.selectedScanNums+scan
            #self.selectedScanNums=[item for item in self.selectedScanNums]
            snum=[int(item.split()[1]) for item in self.scanlines]
            for i in self.selectedScanNums:
                # self.ui.scanListWidget.setItemSelected(self.ui.scanListWidget.item(snum.index(i)),True)
                self.ui.scanListWidget.item(snum.index(i)).setSelected(True)
            self.ui.scanListWidget.setCurrentRow(snum.index(self.selectedScanNums[-1]))
            self.ui.scanListWidget.itemSelectionChanged.connect(self.scanListChanged)
            self.scanListChanged()
            self.ui.statusBar.showMessage('Done')
        except:
            lastnum=int(self.scanlines[-1].split()[1])
            self.messageBox('Please enter the scan number in the range of [1, '+str(lastnum)+']\n'+'and in the format such as "2-5,7".')
            self.ui.scanListWidget.itemSelectionChanged.connect(self.scanListChanged)
            return

        

    TIME_COLUMN='Time_s'
    TIME_START_COLUMN='Time_from_start_s'

    def scanTimes(self,i):
        """Start time of every point of scan ``i`` (s, lss_core.timing), or
        None; cached per SPEC file."""
        from lss_core import timing
        cache=getattr(self,'_scanTimes',{})
        key=(self.specFileName,i)
        if key not in cache:
            p=self.specPar.get(i,{})
            cols={k:v for k,v in self.specData.get(i,{}).items() if isinstance(v,np.ndarray)}
            t=timing.point_times(cols,p.get('Date'),timing.utc_offset(p.get('FileEpoch'),p.get('FileDate')),
                                 series_t0=p.get('SeriesT0'))
            cache[key]=t
            self._scanTimes=cache
        return cache[key]

    def addTimeColumn(self):
        """Offer time as an x axis in the SPEC plot (owner, 2026-11-19; D46):
        Time_s, the true timeline of the selected scans (seconds since the
        earliest selected point), and Time_from_start_s, each scan from its
        own first point (to compare scans as if they started together). From
        lss_core.timing: old files #D + Epoch steps (~1 s, overhead ignored),
        new files Tstart; dates removed: Epoch's own clock."""
        import time as _time
        times={}
        for i in self.selectedScanNums:
            t=self.scanTimes(i)
            length=len(next((v for v in self.specData[i].values() if isinstance(v,np.ndarray)),[]))
            if t.start is None or len(t.start)!=length or length==0:
                return
            times[i]=np.asarray(t.start,float)
        if not times:
            return
        origin=min(float(v[0]) for v in times.values())
        for i,v in times.items():
            self.specData[i][self.TIME_COLUMN]=v-origin
            self.specData[i][self.TIME_START_COLUMN]=v-v[0]
        notes=' '.join(self.scanTimes(self.selectedScanNums[0]).notes)
        clock='' if origin<1e8 else ' (%s UTC)' % _time.strftime('%Y-%m-%d %H:%M:%S',_time.gmtime(origin))
        for name,tip in ((self.TIME_COLUMN,'Seconds since the earliest selected point%s: the selected scans on '
                          'one true timeline. ' % clock),
                         (self.TIME_START_COLUMN,'Seconds since each scan\'s own first point: the scans compared '
                          'as if they had started together. ')):
            if self.ui.spXComboBox.findText(name)<0:
                self.ui.spXComboBox.addItem(name)
            self.ui.spXComboBox.setItemData(self.ui.spXComboBox.findText(name),tip+notes,Qt.ToolTipRole)

    def updateSpecPlotData(self):
        if (self.specFileName is None or len(self.selectedScanNums)==0
                or str(self.ui.spXComboBox.currentText())==''):   # nothing plotted yet: display options do nothing
            return
        self.ui.statusBar.clearMessage()
        self.ui.specPlotMplWidget.canvas.ax.clear()
        self.specResidualItems=[]       # F74: the fit drawn, for its residual panel
        self.specHeightFit=None         # F78: the super-Gaussian of a sample-height scan
        self.ui.PlotWidget.setCurrentWidget(self.ui.specPlotTab)
        self.specData['YCol']=str(self.ui.spYComboBox.currentText())
        self.specData['NCol']=self.specNormColumn()
        self.syncSpecPerSecond()
        self.specRateUnits={}           # F20: the unit of each Y column drawn per second
        title='File: '+self.specFileName+' S# '+listText(np.sort(self.selectedScanNums))
        if self.checkSameScans()==False:
            self.ui.statusBar.showMessage('Error:: The scans are not identical or some scans have no data!!')
        else:
            x=None              # #543: stays None when no selected scan has values in the chosen columns
            for i in self.selectedScanNums:
                tempx=self.specData[i][str(self.ui.spXComboBox.currentText())]
                tempy=self.specData[i][str(self.ui.spYComboBox.currentText())]
                if tempx is None or tempy is None:
                    break
                x=tempx
                y=tempy
                n=self.specData[i][self.specNormColumn()]
                g=self.monitorGainFactor(i,self.specNormColumn()) if self.ui.spNCheckBox.checkState()!=0 else 1.0
                ycol,y2col=str(self.ui.spYComboBox.currentText()),str(self.ui.spY2ComboBox.currentText())
                if y2col=='None':
                    self.label='S '+str(i)
                    self.specPlot(x,y,n,g,i,ycol)
                else: 
                    self.label='S '+str(i)+ycol
                    self.specPlot(x,y,n,g,i,ycol)
                    y2=self.specData[i][y2col]
                    self.label='S '+str(i)+y2col
                    self.specPlot(x,y2,n,g,i,y2col)
                yerr=pl.sqrt(np.abs(y))
                if self.specPerSecond() or self.ui.spNCheckBox.checkState()!=0:
                    y,yerr=self.specYValues(y,n,g,i,ycol)     # F20, Normalize: the fit is made on what is drawn
            self.specFit=None
            if x is None:
                # #543 (found on real data by pytest -m private): the first scan has no values in the chosen X or
                # Y column (no data rows, or #L names more columns than its rows hold), so nothing is drawn and
                # there is no peak to give
                self.ui.specPlotMplWidget.canvas.ax.set_title(title)
                self.notify('S# %s: no values in column %s or %s, so nothing is plotted.'
                            % (listText(np.sort(self.selectedScanNums)),self.ui.spXComboBox.currentText(),
                               self.ui.spYComboBox.currentText()),title='Spec plot')
            elif not self.scanShapeFitApplies(self.selectedScanNums[-1]):
                # #410 (the owner, 2026-12-03: "We should only use it where it's applicable"): a data scan has no
                # shape to fit, so no fit line and no Peak/Cen line on its title (3 of 3.6 s on NX scan 7)
                self.ui.specPlotMplWidget.canvas.ax.set_title(title)
                self.peakPos='%.4f'%x[np.argmax(y)]
                self.peakCenter=self.peakPos
                self.peakFWHM='0'
            else:
                try:
                    # the shape of the scan (lss_core.fitcore.peaks.fit_scan, owner 2026-11-21; P9 fixed): a peak, an
                    # edge (a half-cut: the edge width is the beam size) or a plateau, whichever the data support
                    yerr_=np.asarray(yerr,float)
                    # a sample-height scan against its own motor: good signal and FWHM > 20 µm or no fit (owner, 2026-11-23)
                    last=self.specData[self.selectedScanNums[-1]]
                    first=next((k for k,v in last.items() if isinstance(v,np.ndarray)),None)
                    kw=peaks.height_scan_options() if (peaks.is_height_scan(last.get('ScanLine',''))
                                                       and str(self.ui.spXComboBox.currentText())==first) else {}
                    res=self.scanShapeFit(x,y,yerr_ if np.all(yerr_>0) else None,kw)
                    self.specFit=res
                    self.peakPos='%.4f'%x[np.argmax(y)]
                    if not res.peaks:
                        raise ValueError(res.message)
                    p=res.peaks[0]
                    self.peakCenter='%.4f'%p.centre
                    self.peakFWHM='%.4f'%p.fwhm
                    if res.kind=='edge':
                        self.ui.specPlotMplWidget.canvas.ax.set_title(title+'\n'+'Peak= '+self.peakPos+', Edge= '+self.peakCenter+', Edge Width= '+self.peakFWHM)
                    elif res.kind=='box':
                        self.ui.specPlotMplWidget.canvas.ax.set_title(title+'\n'+'Peak= '+self.peakPos+', Cen= '+self.peakCenter+', Width= '+self.peakFWHM+
                                                                      ', Edge widths= %.4f, %.4f' % (res.edges[0][1],res.edges[1][1]))
                    else:
                        self.ui.specPlotMplWidget.canvas.ax.set_title(title+'\n'+'Peak= '+self.peakPos+', Cen= '+self.peakCenter+', FWHM= '+self.peakFWHM)
                    xf=np.linspace(np.min(x),np.max(x),400)
                    lab='Fit (%s)' % res.kind
                    if self.fitResidualsShown():
                        lab=residuals.chi2_label(lab,res.chi2_dof)
                    V.fit_line(self.ui.specPlotMplWidget.canvas.ax,xf,res.model(xf),colour_='g',label=lab)
                    self.specResidualItems=[(x,y,yerr_,res,'g')]
                    self.scanCenter[self.selectedScanNums[-1]]=float(format(p.centre,'.3f'))
                    if kw:              # a sample-height scan against sh: its width and flatness (F78)
                        self.specHeightFit=self.drawHeightScanFit(x,y,yerr_)
                except:
                    self.peakPos='%.4f'%x[np.argmax(y)]
                    self.peakCenter=self.peakPos
                    self.peakFWHM='0'
        self.drawFitResiduals(self.ui.specPlotMplWidget.canvas.ax,self.specResidualItems)
        self.specPlotSettings()
        if not getattr(self,'specLogKept',''):          # keep the note about a log axis left linear
            self.ui.statusBar.showMessage('Done')
        
    def drawHeightScanFit(self,x,y,yerr):
        """F78 (owner, 2026-11-23): on a sample-height scan, the
        super-Gaussian A exp(-|(h-h0)/w|^p) + b (lss_core.fitcore.peaks.
        fit_super_gaussian) drawn over the data, and its FWHM in µm (sh is in
        mm), p and the Gaussian's χ²/dof on the title's last line: wide and
        flatter than a Gaussian (p > 2) is what a usable scan looks like. No
        verdict: the thresholds are the owner's to give."""
        yerr=np.asarray(yerr,float)
        sg=peaks.fit_super_gaussian(x,y,sigma=yerr if np.all(yerr>0) else None)
        if not sg.ok:
            return sg
        ax=self.ui.specPlotMplWidget.canvas.ax
        xf=np.linspace(np.min(x),np.max(x),400)
        V.fit_line(ax,xf,sg.model(xf),colour_='tab:purple',ls='-.',label='Super-Gaussian (p %.2f)' % sg.p)
        ax.set_title(ax.get_title()+'\n'+sg.summary('µm',1000.0))
        return sg

    def specSaveData(self):
        if len(self.selectedScanNums)==0 or str(self.ui.spXComboBox.currentText())=='':
            self.messageBox('Please select a scan with data to save first!')
            return
        self.saveFileName=QFileDialog.getSaveFileName(caption='Export SPEC scans (the name gets _<scan>_<x>_<y>.txt)',
                                                      directory=self.directory)[0]
        if self.saveFileName=='':   # dialog cancelled
            return
        self.saveFileName=self.exportStem(self.saveFileName)
        cols=[str(c.currentText()) for c in (self.ui.spXComboBox,self.ui.spYComboBox,self.ui.spNComboBox)]
        missing=[i for i in self.selectedScanNums if any(c not in self.specData[i] for c in cols)]
        if missing:   # e.g. the selection changed since the columns were listed
            self.messageBox('Scan(s) %s have no column %s; select scans with the same columns.' % (listText(missing),', '.join(c for c in cols if any(c not in self.specData[i] for i in missing))))
            return
        for i in self.selectedScanNums:
            x=self.specData[i][str(self.ui.spXComboBox.currentText())]
            y=self.specData[i][str(self.ui.spYComboBox.currentText())]
            n=self.specData[i][self.specNormColumn()]
            g=self.monitorGainFactor(i,self.specNormColumn()) if self.ui.spNCheckBox.checkState()!=0 else 1.0
            yerr=pl.sqrt(y)
            self.fname=self.saveFileName+'_'+str(i)+'_'+str(self.ui.spXComboBox.currentText())+'_'+str(self.ui.spYComboBox.currentText())+'.txt'
            if self.ui.spNCheckBox.checkState()!=0:
                yerr=pl.sqrt(y/n**2+y**2/n**3)*g
                y=y/n*g
                self.fname=self.saveFileName+'_'+str(i)+'_'+str(self.ui.spXComboBox.currentText())+'_'+str(self.ui.spYComboBox.currentText())+'_'+self.specNormColumn()+'.txt'
            specscandata=[[x[j],y[j],yerr[j]] for j in range(len(x))]
            np.savetxt(self.fname,specscandata,fmt='%.4f\t%.4e\t%.4e')
            if str(self.ui.spY2ComboBox.currentText())!='None':
                y2=self.specData[i][str(self.ui.spY2ComboBox.currentText())]
                yerr2=pl.sqrt(y2)
                self.fname=self.saveFileName+'_'+str(i)+'_'+str(self.ui.spXComboBox.currentText())+'_'+str(self.ui.spY2ComboBox.currentText())+'.txt'
                if self.ui.spNCheckBox.checkState()!=0:
                    yerr2=pl.sqrt(y2/n**2+y2**2/n**3)*g
                    y2=y2/n*g
                    self.fname=self.saveFileName+'_'+str(i)+'_'+str(self.ui.spXComboBox.currentText())+'_'+str(self.ui.spY2ComboBox.currentText())+'_'+self.specNormColumn()+'.txt'
                specscandata=[[x[j],y2[j],yerr2[j]] for j in range(len(x))]   # was yerr: the Y column's errors
                np.savetxt(self.fname,specscandata,fmt='%.4f\t%.4e\t%.4e')
            
            
    def specPlotSettings(self):
        self.spLogX=self.ui.spLogXCheckBox.checkState()
        self.spLogY=self.ui.spLogYCheckBox.checkState()
        self.spGrid=self.ui.spGridCheckBox.checkState()
        self.ui.specPlotMplWidget.canvas.ax.set_xscale('linear')
        self.ui.specPlotMplWidget.canvas.ax.set_yscale('linear')
        self.ui.specPlotMplWidget.canvas.ax.set_xlabel(str(self.ui.spXComboBox.currentText()))
        self.ui.specPlotMplWidget.canvas.ax.set_ylabel(str(self.ui.spYComboBox.currentText()))
        cols=[str(self.ui.spYComboBox.currentText())]
        if str(self.ui.spY2ComboBox.currentText())!='None':
            cols.append(str(self.ui.spY2ComboBox.currentText()))
        self.ui.specPlotMplWidget.canvas.ax.set_ylabel(' and '.join(self.specYLabel(c) for c in cols))
        self.ui.specPlotMplWidget.canvas.ax.grid(visible=False)
        # a log axis needs a finite positive value to show: without one (all <= 0,
        # or inf after dividing by a zero monitor) matplotlib's log locator raised
        # while drawing (found by the sweep's random walk, 2026-11-23); such an
        # axis stays linear, with a note in the status bar
        ax=self.ui.specPlotMplWidget.canvas.ax

        def positive(get):
            for l in ax.lines:
                v=np.asarray(get(l),dtype=float)
                if np.any(np.isfinite(v)&(v>0)):
                    return True
            return False
        logx=self.spLogX!=0 and positive(lambda l: l.get_xdata())
        logy=self.spLogY!=0 and positive(lambda l: l.get_ydata())
        if logx:
            ax.set_xscale('log')
        if logy:
            ax.set_yscale('log')
        kept=[n for n,want,got in (('x',self.spLogX!=0,logx),('y',self.spLogY!=0,logy)) if want and not got]
        self.specLogKept=('Log %s: nothing positive to show, kept linear' % ' and '.join(kept)) if kept else ''
        if kept:
            self.ui.statusBar.showMessage(self.specLogKept,8000)
        if self.spGrid!=0:
            self.ui.specPlotMplWidget.canvas.ax.grid(visible=True,color='r',linestyle='--')
        # point labels where the point cannot be drawn (not finite, or <= 0 on a
        # log axis) are hidden: matplotlib clips such a position to a finite but
        # enormous pixel offset, and FreeType raised 'raster overflow' there
        for t in self.ui.specPlotMplWidget.canvas.ax.texts:
            px,py=(float(v) for v in t.get_position())
            t.set_visible(bool(np.isfinite(px) and np.isfinite(py)
                               and (not logx or px>0) and (not logy or py>0)))
        if self.ui.spLegendCheckBox.checkState()!=0:
            self.ui.specPlotMplWidget.canvas.ax.legend(loc=self.ui.spLegendLocComboBox.currentIndex()+1,frameon=False,scatterpoints=0,numpoints=1)
        self.ui.specPlotMplWidget.canvas.draw()
            
        
    def specPlot(self,x,y,n,g=1.0,scannum=None,column=None):
        y,yerr=self.specYValues(y,n,g,scannum,column)
        ax=self.ui.specPlotMplWidget.canvas.ax
        V.points(ax,x,y,yerr,k=len(ax.containers),label=self.label,joined=True,log=self.ui.spLogYCheckBox.isChecked())
        if not self.spPointLabelsCheckBox.isChecked():
            return
        index_labels(self.ui.specPlotMplWidget.canvas.ax,x,y,range(len(x)),color='r')   # F113
        
    def checkSameScans(self):
        scanvar=[self.specData[i]['ScanVar'] for i in self.selectedScanNums]
        return all(x==scanvar[0] for  x in scanvar)
    
    def checkSameQzs(self,qzvalues):
        return all(np.abs(x-qzvalues[0])<0.0001 for x in qzvalues)
        
    def checkSameArrays(self,anyarray):
        return all(x==anyarray[0] for x in anyarray)
        
    def updateMcaImageList(self):
        if not self.mcaPreread([self.mcafhead+str(i)+self.mcaftail for i in self.selectedScanNums]):
            return                      # stopped, or a newer selection listed its own files meanwhile (#564)
        # self.disconnect(self.ui.imageListWidget,SIGNAL('itemSelectionChanged()'),self.imageSelectedScanChanged)
        self.ui.imageListWidget.itemSelectionChanged.disconnect(self.imageSelectedScanChanged)
        self.ui.statusBar.clearMessage()
        self.ui.scanListWidget.blockSignals(True)
        for i in self.selectedScanNums:
            row=self.scanRow(i)
            if row is not None:
                self.ui.scanListWidget.item(row).setSelected(True)
        self.ui.scanListWidget.blockSignals(False)
        self.mcaFileNames=[self.mcafhead+str(i)+self.mcaftail for i in self.selectedScanNums]
        self.mcaData={}
        self.mcaPar={}
        self.mcaAbsorber={}     # absorber setting n of each spectrum's scan (None: unknown)
        self.mcaScanOf={}       # SPEC scan number of each spectrum
        elements=bool(self.prefs.get('mca_elements',False))
        if elements:
            self.mcaElementSpectra={}       # spectrum n -> (its file's ElementSpectra, the point in it) (#570)
            self.mcaElementsFiles=[]
        self.mcaRateSpectra={}              # the same whatever the preference: the pile-up's rates (#421, #656)
        self.mcaElementsCache={k:v for k,v in self.mcaElementsCache.items() if k in self.mcaFileNames}   # bounded
        start=0
        multi=False                         # a file of several elements is listed, whatever the preference (#738)
        present=set()                       # its elements, whatever the preference (#738: the Data strip's ticks)
        try:
            for i in range(len(self.mcaFileNames)):
                # parsed once per file version (lss_core.mcafiles): a selection change re-read every selected file;
                # the elements read whatever the preference, for the pile-up correction's rates (#421)
                data,par,es=self.mcaElementsRead(self.mcaFileNames[i])      # kept: a new selection reads nothing
                spar=self.specPar.get(self.selectedScanNums[i],{})
                n=spar.get('Absorber')
                abstext='' if n is None else '\tAbs=%g' % n + ('' if 'AbsorberFrom' not in spar else ' (#A of S%d)' % spar['AbsorberFrom'])
                here=sorted({par[j].get('Channel') for j in range(data['NumOfScans'])}-{None})
                spectra=fluorescence.combine_channels([(data[j],par[j]) for j in range(data['NumOfScans'])],
                                                      self.mcaChannels(available=here if len(here)>1 else None))
                kept=self.mcaElementsKept(es,len(spectra))
                multi=multi or kept is not None
                if kept is not None:
                    present.update(int(e) for e in es.elements)
                if kept is not None and elements:
                    self.mcaElementsFiles.append(es)
                for j,(dj,pj) in enumerate(spectra):
                    if kept is not None:
                        self.mcaRateSpectra[start]=(es,kept[j])
                        if elements:
                            self.mcaElementSpectra[start]=(es,kept[j])      # by point of the file, not by row
                    self.mcaData[start]=dj
                    self.mcaPar[start]=pj
                    self.mcaAbsorber[start]=n
                    self.mcaScanOf[start]=self.selectedScanNums[i]
                    chtext='\tch '+','.join(map(str,pj['Channels'])) if 'Channels' in pj else ''
                    self.ui.imageListWidget.addItem('S# '+str(self.selectedScanNums[i])+'\tmS# '+str(j+1)+'\tQz='+str(self.mcaPar[start]['Q'][2])+abstext+chtext)
                    tagImageItem(self.ui.imageListWidget.item(self.ui.imageListWidget.count()-1),self.selectedScanNums[i],j+1,'mS# %d' % (j+1))
                    start=start+1
        except:
            self.messageBox('MCA file(s) of selected scans do not exit!')
        self.noteMcaAbsorbers()
        self.ui.imageListWidget.itemSelectionChanged.connect(self.imageSelectedScanChanged)
        # whatever the preference: the element sub-tabs show for such a file, with the per-element fits off saying so
        # (mcaElementsTabsOn); every other use of it asks the preference too
        self.mcaElementsMulti=multi
        self.mcaElementsAvail=tuple(sorted(present))
        self.updateMcaElementsRow()
        
    MONC_PHOTONS='Monc Photons'
    GAIN_TIP='Divides by M x S / (5 uA/V) instead of the Monc counts M, so that scans at different gains share a scale.'
    PHOTON_TIP='Divides by the incident photons through the Monc chamber instead of the Monc counts; one setting for the whole window.'

    def initMonitorGainOption(self):
        """The window-wide Monc normalisation: the gain correction (F52) and per incident photon (F54).
        Since 2026-11-30 (the owner, #292) the gain correction is on by default and lives in the status bar's
        badge menu, and "per photon" is the source "Monc Photons" in the SpecPlot and MCA monitor lists (and the
        badge menu); the rows' "/ gain" and "/ photon" boxes are gone. monitorGain is the gain in use (also on with
        Monc Photons); monitorGainChoice is the user's own gain setting, kept while Monc Photons is chosen."""
        self.monitorGainChoice=True          # the owner's default (2026-11-30, #292)
        self.monitorGain=True
        self.monitorPhotons=False
        self.absorberUnknownNoted=set()     # (SPEC file, scan) with no readable #A, said once
        c=self.ui.mcaNormComboBox
        c.insertItem(c.findText('Monc')+1,self.MONC_PHOTONS)
        c.setItemData(c.findText(self.MONC_PHOTONS),addendumtip.text(self.PHOTON_TIP,'main.norm-photons'),
                      Qt.ToolTipRole)
        addendumtip.tip(c,'The monitor the spectra are divided by, or None for raw counts.','mca.normalize')
        c.currentIndexChanged.connect(lambda _i: self.monitorSourceChanged(c))
        n=self.ui.spNComboBox
        n.currentIndexChanged.connect(lambda _i: self.monitorSourceChanged(n))
        addendumtip.tip(n,self.NORMALIZE_SOURCE_TIP,'specplot.normalize-source')
        b=self.ui.spNCheckBox
        b.setText('Normalize by')
        addendumtip.tip(b,self.NORMALIZE_TIP,'specplot.normalize')
        self.ui.spNLabel.hide()                # "N:" said nothing; the box says it now

    def initSpecPointLabels(self):
        """Option (F55), on by default: the SPEC plot labels each point
        with its index in the scan (red numbers). Unticked, no labels."""
        from PyQt5.QtWidgets import QCheckBox
        box=QCheckBox('Point #')
        box.setObjectName('spPointLabelsCheckBox')
        addendumtip.tip(box,'Label each point of the SPEC plot with its index in the scan.','specplot.point-labels')
        box.setChecked(True)
        layout=self.ui.horizontalLayout_8
        layout.insertWidget(layout.indexOf(self.ui.spLegendCheckBox)+1,box)
        self.spPointLabelsCheckBox=box
        box.stateChanged.connect(self.updateSpecPlotData)

    # the SpecPlot row's short tooltips; each control's explanation is its entry in the Addendum (rule 9)
    NORMALIZE_TIP='Divide each Y column by the source on the right, so that changes of the beam drop out.'
    NORMALIZE_SOURCE_TIP='What Y is divided by when Normalize by is ticked: a scan column, Monc, or Monc Photons.'
    PER_SECOND_TIP='Plot the Y columns as counts per second.'

    def initSpecPerSecond(self):
        """F20 (#192): "per s" on the SPEC plot: the Y columns as counts per second, N/t with t the point's
        Seconds and the counts' Poisson error; Monc in photons/s with Monc Photons (F54). Off by default. Since
        2026-11-30 (the owner, #292) it no longer unticks Normalize, nor Normalize it: while Normalize divides by a
        counter the time is divided out already, so the box is greyed out and shown ticked, and the user's own
        setting (specPerSecondChoice) comes back when Normalize is unticked."""
        from PyQt5.QtWidgets import QCheckBox
        box=QCheckBox('per s')
        box.setObjectName('spPerSecondCheckBox')
        addendumtip.tip(box,self.PER_SECOND_TIP,'specplot.per-second')
        layout=self.ui.horizontalLayout_10
        layout.insertWidget(layout.indexOf(self.ui.spNComboBox)+1,box)
        self.spPerSecondCheckBox=box
        self.specPerSecondChoice=False
        self.specRateUnits={}
        box.toggled.connect(self.specPerSecondClicked)
        self.ui.spNCheckBox.stateChanged.connect(lambda _s: self.syncSpecPerSecond())
        self.ui.spNComboBox.currentIndexChanged.connect(lambda _i: self.syncSpecPerSecond())

    def specPerSecondClicked(self,on):
        if not self.spPerSecondCheckBox.isEnabled():
            return                            # shown ticked while the time is divided out; the choice is kept
        self.specPerSecondChoice=bool(on)
        self.updateSpecPlotData()

    def defaultSpecNormalize(self):
        """#478, on a default fill only (a new scan selection): Normalize starts unticked when the Y1 it filled in
        is the normalisation column itself (a scan whose detector is Monc, or any other column that is the
        source), since Y / Y is 1. A scan after it, whose Y1 is not the source, gets back the tick this method
        took away; the user's own choice is never touched."""
        box=self.ui.spNCheckBox
        same=str(self.ui.spYComboBox.currentText())==self.specNormColumn()
        if same and box.isChecked():
            self._spNAutoOff=True
            box.setChecked(False)
        elif not same and getattr(self,'_spNAutoOff',False):
            self._spNAutoOff=False
            box.setChecked(True)

    def specNormColumn(self):
        """The column SpecPlot divides by: Monc for Monc Photons (its factor is the per-photon one)."""
        text=str(self.ui.spNComboBox.currentText())
        return 'Monc' if text==self.MONC_PHOTONS else text

    def specIsCounter(self,column):
        """True when ``column`` counts over the point's counting time (a monitor, a detector, Seconds), false for
        a position (the scanned motors, H K L, Epoch): the columns from the first of Epoch and Seconds on, Epoch
        itself excepted. Without either, every column but the first and H K L."""
        if column in (self.MONC_PHOTONS,'Seconds'):
            return True
        scans=getattr(self,'selectedScanNums',None) or []
        try:
            cols=list(self.specData[scans[0]]['ScanVar'])
        except (KeyError,IndexError,TypeError):
            return True
        if column not in cols or column=='Epoch':
            return False
        marks=[cols.index(m) for m in ('Epoch','Seconds') if m in cols]
        if marks:
            return cols.index(column)>min(marks)
        return column not in ('H','K','L') and cols.index(column)>0

    def specTimeDividedOut(self):
        """True while Normalize divides by a counter: per monitor count, the counting time is divided out."""
        return self.ui.spNCheckBox.checkState()!=0 and self.specIsCounter(str(self.ui.spNComboBox.currentText()))

    def syncSpecPerSecond(self):
        """per s greyed out and shown ticked while the time is divided out, else the user's own setting."""
        box=getattr(self,'spPerSecondCheckBox',None)
        if box is None:
            return
        out=self.specTimeDividedOut()
        box.blockSignals(True)
        box.setEnabled(not out)
        box.setChecked(True if out else self.specPerSecondChoice)
        box.blockSignals(False)

    def specYLabel(self,column):
        """The Y axis label of ``column`` as drawn (#292): what it is divided by, and its rate unit."""
        units=getattr(self,'specRateUnits',{}) if self.specPerSecond() else {}
        text=str(column)
        if self.ui.spNCheckBox.checkState()!=0:
            src=str(self.ui.spNComboBox.currentText())
            if src==self.MONC_PHOTONS and self.monitorPhotons:
                text+=' / incident photon'
            elif src in ('Monc',self.MONC_PHOTONS) and self.monitorGain:
                text+=' / Monc (gain-corrected)'
            else:
                text+=' / '+self.specNormColumn()
        if column in units:
            text+=' (%s)' % units[column]
        return text

    def specPerSecond(self):
        """True when the SPEC plot shows its Y columns per second: the user ticked "per s" and Normalize does not
        divide the time out already."""
        return bool(getattr(self,'specPerSecondChoice',False)) and not self.specTimeDividedOut()

    def specRate(self,scannum,column,y):
        """(values, errors, unit) of column ``column`` of scan ``scannum`` (values ``y``) per second (F20,
        lss_core.rates), or None without a Seconds column (said once)."""
        from lss_core import rates
        data=self.specData.get(scannum,{}) if isinstance(self.specData,dict) else {}
        t=data.get('Seconds')
        if t is None:
            seen=getattr(self,'rateUnknownNoted',set())
            if (self.specFileName,scannum) not in seen:
                seen.add((self.specFileName,scannum))
                self.rateUnknownNoted=seen
                self.notify('Scan %s: no Seconds column, so no per-second values; plotted as counts.' % scannum,
                            title='Per second',level='warning')
            return None
        if str(column).lower()=='monc' and self.monitorPhotons:
            spar=self.specPar.get(scannum,{})
            wl=spar.get('Wavelength')
            e=absorbers.energy_kev(wl) if isinstance(wl,(int,float)) and wl>0 else None
            ph=rates.monitor_photons_per_second(y,t,e,spar.get('MoncGain'))
            if ph is not None:
                return ph[0],ph[1],'photons/s'
            seen=getattr(self,'photonRateUnknownNoted',set())
            if (self.specFileName,scannum) not in seen:
                seen.add((self.specFileName,scannum))
                self.photonRateUnknownNoted=seen
                self.notify('Scan %s: photons/s not known (%s); Monc shown in counts/s.'
                            % (scannum,'no Monc gain' if spar.get('MoncGain') is None else
                               'energy unknown' if e is None else 'energy %.3g keV outside 5-30 keV' % e),
                            title='Per second',level='warning')
        r,err=rates.per_second(y,t)
        return r,err,'counts/s'

    def specYValues(self,y,n,g=1.0,scannum=None,column=None):
        """(values, errors) the SPEC plot draws for a Y column: per monitor with Normalize (by a counter: the
        time is divided out, #292), per second (F20) when "per s" applies, else the counts with √counts. Per
        second and normalised by a position column (H, K, L, a motor): the rate over it, the position exact."""
        if self.specPerSecond() and scannum is not None:
            r=self.specRate(scannum,column,y)
            if r is not None:
                self.specRateUnits[str(column)]=r[2]
                if self.ui.spNCheckBox.checkState()!=0:
                    return r[0]/n*g,np.abs(r[1]/n*g)
                return r[0],r[1]
        yerr=pl.sqrt(y)
        if self.ui.spNCheckBox.checkState()!=0:
            yerr=pl.sqrt(y/n**2+y**2/n**3)*g
            y=y/n*g
        return y,yerr

    def initAbsFacFromEnergy(self):
        """Option (F49), on by default: the Absorber factor field follows
        the energy of the selected scans (#W), 50 um Al per unit at 10 keV
        and below (lss_core/absorbers.py, NIST SRD 126). Unticked, the
        typed value is used, as before. Where the foil is not known (above
        10 keV; Cu at 30 keV) the field keeps its value and the Messages
        pane says so."""
        from PyQt5.QtWidgets import QCheckBox
        box=QCheckBox('from E')
        box.setObjectName('absFacEnergyCheckBox')
        addendumtip.tip(box,'Set the absorber factor from the energy of the selected scans.','main.absorber-from-e')
        box.setChecked(True)
        layout=self.ui.horizontalLayout_26
        layout.insertWidget(layout.indexOf(self.ui.AbsFacLineEdit)+1,box)
        self.absFacEnergyCheckBox=box
        self.ui.AbsFacLineEdit.setReadOnly(True)
        self.absFacEnergyNoted=set()
        box.stateChanged.connect(self.setAbsFacFromEnergy)

    def setAbsFacFromEnergy(self,state=None):
        on=self.absFacEnergyCheckBox.isChecked()
        self.ui.AbsFacLineEdit.setReadOnly(on)
        if not on and isinstance(self.absfac,absorbers.Foils):   # a typed value replaces the foils
            self.ui.AbsFacLineEdit.setText(str(absorbers.factor_at(self.absfac.energy_kev)[0]))
        self.notify('Absorber factor: '+('from the energy of the selected scans' if on else 'typed value'),
                    title='Absorbers',level='info')
        if on:
            self.absFacFromEnergy()

    def absFacFromEnergy(self):
        """Set the Absorber factor field from the selected scans' energy,
        when the "from E" option is on. Returns the factor set, or None."""
        box=getattr(self,'absFacEnergyCheckBox',None)
        if box is None or not box.isChecked():
            return None
        known,unknown={},{}
        for i in getattr(self,'selectedScanNums',[]):
            wl=self.specPar.get(i,{}).get('Wavelength')
            e=absorbers.energy_kev(wl) if isinstance(wl,(int,float)) and wl>0 else None
            cal=absorbers.calibrated(e) if self.prefs['calibrated_foils'] else None
            a,why=(cal,'calibrated foils at %.2f keV' % cal.energy_kev) if cal is not None else absorbers.factor_at(e)
            (known.setdefault((a,why),[]) if a is not None else unknown.setdefault(why,[])).append(i)
        for why,scans in unknown.items():
            key=(self.specFileName,why)
            if key not in self.absFacEnergyNoted:
                self.absFacEnergyNoted.add(key)
                self.notify('Scan(s) %s: %s; the Absorber factor field keeps %s. Untick "from E" to type a '
                            'value.' % (listText(scans),why,self.ui.AbsFacLineEdit.text()),title='Absorbers')
        if not known:
            return None
        first=min(known,key=lambda k:known[k][0])     # the factor of the first selected scan
        if len(known)>1:
            self.notify('The selected scans are at energies with different absorber factors: '
                        +'; '.join('scan(s) %s: %s' % (listText(v),k[1] if isinstance(k[0],absorbers.Foils) else '%s, %s' % k)
                                   for k,v in sorted(known.items(),key=lambda kv:kv[1][0]))
                        +'. One is applied to all: %s. Reduce them separately.' % first[1],title='Absorbers')
        if isinstance(first[0],absorbers.Foils):
            if self.absfac!=first[0] or self.ui.AbsFacLineEdit.text()!='cal':
                self.ui.AbsFacLineEdit.setText('cal')
                self.absfac=first[0]
            addendumtip.tip(self.ui.AbsFacLineEdit,'cal: %s, measured; untick "from E" to type a factor per unit instead.' % first[1],
                            'main.absorber-ratio')
        elif self.ui.AbsFacLineEdit.text()!=str(first[0]):
            self.ui.AbsFacLineEdit.setText(str(first[0]))
            self.notify('Absorber factor %s per unit: %s.' % first,title='Absorbers',level='info')
        return first[0]

    def absorberModel(self):
        """The absorber factor in use: the calibrated foils
        (lss_core.absorbers.Foils) or the number in the field."""
        if isinstance(self.absfac,absorbers.Foils):
            return self.absfac
        try:
            value=float(self.ui.AbsFacLineEdit.text())
        except ValueError:
            return self.absfac
        return value if value>0 else self.absfac

    def absorberText(self):
        a=self.absorberModel()
        return ('the calibrated foils (File > Preferences)' if isinstance(a,absorbers.Foils)
                else 'absfac^n with absfac %s (the Absorber factor field)' % a)

    # ---- Tools menu (lss_toolbox; docs/TOOLS.md) ----------------------------

    def initToolsMenu(self):
        """Tools menu: every demonstration and figure generator of the
        repository, run from its current code in its own process (the
        catalogue is lss_toolbox/catalog.py; the window is built when first
        asked for: self.toolsWindow)."""
        from lss_toolbox import menu as toolsmenu
        self.ui.menuTools=toolsmenu.install(self,spec_file=lambda:self.specFileName,
                                            open_spec=lambda path:self.openSpecFile(fname=path),
                                            notify=lambda text:self.notify(text,'Tools','info'))
        import framecopy
        self.ui.menuTools.addSeparator()
        self.ui.actionCompressFrames=framecopy.make_action(self,self.compressFramesToCopy)
        self.ui.menuTools.addAction(self.ui.actionCompressFrames)

    def compressFramesToCopy(self,src=None,dst=None,workers=None):
        """Tools > Compress frames to a copy… (#581; framecopy): the two folders asked for when not given, refused
        with the reason when lss_core.tiffpack.check_folders says no, then the copy on a worker thread with the
        status bar's progress and Cancel; the summary goes to Messages. Returns the Summary, or None."""
        import framecopy
        from lss_core import tiffpack
        if src is None or dst is None:
            start=os.path.dirname(self.specFileName) if getattr(self,'specFileName',None) else ''
            got=framecopy.ask_folders(self,start)
            if got is None:
                return None
            src,dst=got
        why=tiffpack.check_folders(src,dst)
        if why:
            self.notify('Not compressed: %s.'%why,title=framecopy.LABEL,level='warning')
            return None
        try:
            summary=self.runInBackground(framecopy.LABEL,framecopy.work,src,dst,workers=workers)
        except ValueError as e:
            self.notify('Not compressed: %s'%e,title=framecopy.LABEL,level='warning')
            return None
        except Exception as e:          # noqa: BLE001 (#581 review: a full disk, a folder refused by Windows)
            self.log.exception('Compress frames: %s to %s',src,dst)
            self.notify('Compressing %s stopped by an error: %s. What was copied stays; run it again to carry on.'
                        %(src,e),title=framecopy.LABEL,level='error')
            return None
        if summary is statusprogress.BUSY:
            return None
        self.notify(framecopy.summary_text(src,dst,summary),title=framecopy.LABEL,
                    level='warning' if summary.kept or summary.stopped else 'info')
        return summary

    # ---- preferences (File > Preferences) ---------------------------------

    def initPreferences(self):
        from PyQt5.QtWidgets import QAction
        act=QAction('Preferences...',self)
        act.setObjectName('actionPreferences')
        act.setToolTip('The reduction options, absorber foils, Ref Patch, the fluorescence detector, saving, the ORSO '
                       'header, layout and plotting; kept between sessions')
        self.ui.menuFile.insertAction(self.ui.actionQuit,act)
        act.triggered.connect(self.showPreferences)
        self.ui.actionPreferences=act
        self.preferencesDialog=None
        self.applyMapPreferences()            # #415: the saved figures' maps from the start

    def applyPlotWeight(self):
        """Set the 1D plots' line weight from the preference plot_line_weight (lss_core.plotstyle)."""
        V.set_weight(plotstyle.weight_from_prefs(self.prefs))

    def redrawDataPlots(self):
        """Redraw the tabs' 1D plots that show something, after a change of look (the line weight)."""
        for i in range(self.ui.PlotWidget.count()):
            if self.plotTabCanvases(i):
                views=self.plotTabViews(i)       # a change of style only: the zoom stays (owner, 2026-12-01)
                self.redrawPlotTab(i)
                self.restorePlotTabViews(i,views)
        tab=getattr(self,'dynamicsTab',None)     # added at run time: no entry in redrawPlotTab's table
        if tab is not None and getattr(tab,'res',None) is not None:
            try:
                tab.redraw()
            except Exception:
                self.log.exception('line weight: the Dynamics tab was not redrawn')

    def mapInterpolation(self,key='map_display'):
        """matplotlib's resampling for maps on screen ('map_display') or in saved figures ('map_export'; None: as
        on screen)."""
        v=self.prefs.get(key,'fast' if key=='map_display' else 'smooth')
        if key=='map_export' and v==display.MAP_EXPORT_AS_SHOWN:
            return None
        return display.MAP_INTERPOLATION.get(v,display.MAP_INTERPOLATION['fast' if key=='map_display' else 'smooth'])

    def applyMapPreferences(self):
        """The Plotting preferences on the maps drawn now (GISAXS and the GID map, each on its image panel) and on
        their next Save image… (#415, #465 plan 2)."""
        shown=self.mapInterpolation()
        if hasattr(self,'pilGisaxs'):          # the GISAXS panel (#465 plan 2): a map shown is updated in place
            self.pilGisaxs.set_interpolation('bicubic' if shown=='bicubic' else 'nearest',self.mapInterpolation('map_export'))
        if hasattr(self,'pilGid'):             # the GID map's panel (#465 plan 2), likewise
            self.pilGid.set_interpolation('bicubic' if shown=='bicubic' else 'nearest',self.mapInterpolation('map_export'))

    def setMapPreference(self,key,value):
        self.setPreference(key,value)
        self.applyMapPreferences()

    def showPreferences(self):
        if self.preferencesDialog is None:
            self.preferencesDialog=self.buildPreferences()
        self.preferencesDialog.show()
        self.preferencesDialog.raise_()

    def buildPreferences(self):
        """File > Preferences, built from prefsdialog's table (#465 plan 3)."""
        return prefsdialog.build(self)

    def showExperimentLayouts(self,maximized=False):
        """Open the Experiment layout (expgui/window.py) on the open SPEC file, or raise it; ``maximized``: shown
        maximized. It has no Qt parent (a window of its own: Qt counts it as a visible window when this one is
        hidden, and it has its own taskbar button) and keeps this window as its ``oldWindow`` (the shared preferences,
        its hooks); this window keeps it alive (experimentLayoutsWindow). With this window's icon. A layout that fails
        while it is built or first shown is stopped and let go (dropExperimentLayouts), and the error raised again."""
        w=getattr(self,'experimentLayoutsWindow',None)
        if w is not None:
            w.showMaximized() if maximized else w.show()
            w.raise_()
            return w
        from expgui.window import ExperimentWindow      # lazily: nothing is built until opened
        path=getattr(self,'specFileName',None)
        path=str(path) if path and os.path.exists(str(path)) else None
        try:
            w=self.experimentLayoutsWindow=ExperimentWindow(None,path,old_window=self)
            if not self.windowIcon().isNull():
                w.setWindowIcon(self.windowIcon())
            w.showMaximized() if maximized else w.show()
        except Exception:
            self.dropExperimentLayouts()
            raise
        return w

    def switchToLayout(self,keep=True):
        """View > Switch to the Experiment layout (the flip, 2026-12-24: the layout is the default window): the choice
        kept for the next start (Preferences' Starts in) unless ``keep`` is False (the start itself,
        LSS_Reader.show_start), the layout shown maximized on this window's SPEC file (opened in it when it has none
        or another), and this window hidden, built still: the layout's oldWindow, with the ngui prototype (a window of
        its own, which would stay over the layout). Returns the layout."""
        if keep:
            self.setPreference('start_window','layout')
        lay=self.showExperimentLayouts(maximized=True)
        path=getattr(self,'specFileName',None)
        if path and os.path.exists(str(path)) and not same_file(lay.spec_path,path):
            lay.open_spec(str(path))
        self.hiddenForLayout=True
        self.hide()
        later=getattr(lay,'take_old_later',None)
        if later is not None:                 # #884: a classic GID page on show takes this window's pages again
            later()
        ngui=getattr(self,'nguiWindow',None)
        if ngui is not None:
            ngui.hide()
        lay.raise_()
        lay.activateWindow()
        return lay

    def switchToOldGui(self):
        """The layout's View > Switch to the old GUI, when this window is its oldWindow: the choice kept for the next
        start, this window shown maximized on the layout's SPEC file (opened here when this window has none or
        another), the ngui prototype opened or shown again, as at a start, when its preference is on. The layout hides
        itself."""
        self.setPreference('start_window','old')
        lay=getattr(self,'experimentLayoutsWindow',None)
        path=getattr(lay,'spec_path',None)
        if path and os.path.exists(str(path)) and not same_file(getattr(self,'specFileName',None),path):
            self.openSpecFileNamed(str(path))
        self.giveBackBorrowed()               # #884: the pages the layout borrowed, back before this window shows
        self.hiddenForLayout=False
        self.showMaximized()
        self.raise_()
        self.activateWindow()
        if self.prefs.get('ngui',False):
            self.setNgui(True)
        return self

    def giveBackBorrowed(self):
        """#884: the pages the Experiment layout's GID › Map & cuts (classic) borrowed from this window, given back to
        their places (ExperimentWindow.give_back_old); nothing when none is borrowed. Before this window shows: its
        switch, and showEvent for any other path."""
        lay=getattr(self,'experimentLayoutsWindow',None)
        give=getattr(lay,'give_back_old',None)
        if give is not None:
            try:
                give()
            except RuntimeError:              # its C++ side gone
                pass

    def layoutOnShow(self):
        """The Experiment layout when it is the window on show (this one hidden, it visible), else None."""
        lay=getattr(self,'experimentLayoutsWindow',None)
        if lay is None or self.isVisible():
            return None
        try:
            return lay if lay.isVisible() else None
        except RuntimeError:              # its C++ side gone
            return None

    def dropExperimentLayouts(self):
        """Let go of a layout that failed while built or shown (showExperimentLayouts, LSS_Reader.show_start): its
        work stopped as its closeEvent stops it (ExperimentWindow.stop_work: runs, Compare presets, the frame copy,
        timers), hidden and deleted, never closed (its closeEvent would close this window too)."""
        lay=getattr(self,'experimentLayoutsWindow',None)
        self.experimentLayoutsWindow=None
        if lay is not None:
            try:
                lay.stop_work(timers=True)
            except Exception:                 # noqa: BLE001 (a broken layout: it goes all the same)
                self.log.info('the failed layout\'s work not stopped',exc_info=True)
            try:
                lay.hide()
                lay.deleteLater()
            except RuntimeError:
                pass

    def setNgui(self,on):
        """Open (on) or close the ngui prototype window (F82), and keep the choice. The window is a child
        of this one (Qt.Window), so it closes and is disposed with it."""
        self.setPreference('ngui',bool(on))
        w=getattr(self,'nguiWindow',None)
        if on:
            if w is None:
                from ngui.window import open_window      # lazily: the prototype costs nothing when off
                self.nguiWindow=open_window(self)
            else:
                w.show()
                w.raise_()
        elif w is not None:
            w.close()
            w.deleteLater()
            self.nguiWindow=None

    # ---- #570: the seven elements of the MCA detector (preference mca_elements, off by default) ----

    MCA_ELEMENTS_VIEW=dict(show_elements=False,show_sum=True,show_combined=True,show_ratio=False)
    MCA_ELEMENTS_SWITCHES=(('show_elements','mcaShowElementsCheckBox','Elements',
                            'Shows the chosen elements\' own results beside the sum.','mca.show-elements'),
                           ('show_sum','mcaShowSumCheckBox','Sum',
                            'Shows the sum\'s result, as Sum All and Fit lines give it.','mca.show-sum'),
                           ('show_combined','mcaShowCombinedCheckBox','Combined',
                            'Shows the elements\' combined result.','mca.show-combined'),
                           ('show_ratio','mcaShowRatioCheckBox','Ratio',
                            'Shows each element\'s result divided by the sum\'s.','mca.show-ratio'))

    def resetMcaElements(self):
        """The window's state for the elements, as a SPEC file opens: no selection of the file's own (the Preferences'
        ``mca_channels`` is the default), the switches at their defaults, nothing read or fitted. The default the file
        opened with is not held yet (``mcaElementsDefaultAtOpen``: Fit setup's "Default for new files" holds it once
        ticked, m01 a2)."""
        self.mcaElementsChosen=None
        self.mcaElementsDefaultAtOpen=None
        self.mcaElementsView=dict(self.MCA_ELEMENTS_VIEW)
        self.mcaElementsCache={}
        self.mcaElementSpectra={}
        self.mcaElementsFiles=[]
        self.mcaElementsMulti=False
        self.mcaElementsAvail=()
        self.mcaElementsData=None       # with the caches above: nothing of the last file's elements is kept
        self.forgetMcaCompare()
        self.mcaElementsSettled=False   # no state of this file's own yet (its saved Settings, a choice, a switch)
        self.updateMcaElementsRow()

    def mcaPreread(self,paths):
        """#564: the MCA files ``paths`` not yet in memory are read on a worker thread (lss_core.mcafiles.preread,
        the status bar's progress and Cancel) while the window keeps handling events, so that a first click on a scan
        whose files sit on a network share no longer freezes it; the list is then built from memory. False where it
        was stopped, or where a newer selection's listing started meanwhile (it lists its own files; this one is
        dropped)."""
        gen=self.__dict__.get('mcaLoadGen',0)+1
        self.mcaLoadGen=gen
        elements=True                   # the elements read whatever the preference: the pile-up's rates (#421)
        cache=getattr(self,'mcaElementsCache',None)
        if cache is None:
            cache=self.mcaElementsCache={}
        def known(p):
            if elements:
                hit=cache.get(p)
                return hit is not None and hit[0] is not None and hit[0]==mcafiles.file_key(p,self.beamline)
            return mcafiles.CACHE.has(p)
        todo=[p for p in paths if not known(p)]
        if not todo:
            return True
        try:
            got=self.runInBackground('Reading MCA files',mcafiles.preread,todo,self.beamline,elements)
        except progressmod.Cancelled:
            self.notify('Reading the MCA files was stopped; select the scans again to read them.',
                        title='MCA',level='info')
            return False
        if got is statusprogress.BUSY:     # an older listing is still reading: this newest one reads its own, here
            return True
        for path,(key,out,why) in (got or {}).items():
            if why:
                self.log.info('per-element fits: %s read as a sum only (%s)',os.path.basename(path),why)
            if key is not None:
                self.mcaElementsCache[path]=(key,out)
        return self.mcaLoadGen==gen

    def mcaElementsRead(self,path):
        """(Data, Par, ElementSpectra or None) of an MCA file, read once per version of the file: choosing other
        elements sums the spectra already read (the cache), it does not read the file again."""
        key=mcafiles.file_key(path,self.beamline)
        hit=self.mcaElementsCache.get(path)
        if key is not None and hit is not None and hit[0]==key:
            return hit[1]
        data,par=mcafiles.read_mca(path,beamline=self.beamline)
        es=None
        try:
            es=mcaelements.read(path)
        except Exception as e:      # a file the sum reads: the elements are left out, not the file
            self.log.info('per-element fits: %s read as a sum only (%s)',os.path.basename(path),e)
        out=(data,par,es)
        if key is not None:
            self.mcaElementsCache[path]=(key,out)
        return out

    def mcaElementsKept(self,es,n):
        """The points of ``es`` that ``combine_channels`` kept for the elements now chosen (a point where none is
        present is dropped), in its order; None for a single-element file or when they do not number ``n``."""
        if es is None or len(es.elements)<2:
            return None
        idx=es.indices(self.mcaChannels(available=es.elements))
        kept=[p for p in range(es.counts.shape[0]) if es.present[p,idx].any()] if idx else []
        return kept if len(kept)==n else None

    def setupMcaElementsRow(self):
        """#570: the row under Fit lines: the four view switches, hidden unless the preference is on and the file has
        several elements. Built in code (like the Fit check sub-tab). The seven element ticks, All and Centre are in
        the Data strip above the sub-tabs since #738 (setupMcaDataStrip)."""
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QCheckBox
        self.setupMcaDataStrip()
        host=self.ui.horizontalLayout_37.parent()
        row=QWidget(self.ui.mcaTab)
        row.setObjectName('mcaElementsRow')
        v=QVBoxLayout(row)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(2)
        low=QHBoxLayout()
        low.setSpacing(4)
        v.addLayout(low)
        self.mcaElementSwitches={}
        for key,name,text,short,entry in self.MCA_ELEMENTS_SWITCHES:
            c=QCheckBox(text,row)
            c.setObjectName(name)
            addendumtip.tip(c,short,entry)
            c.toggled.connect(lambda on,k=key:self.mcaElementsSwitched(k,on))
            low.addWidget(c)
            self.mcaElementSwitches[key]=c
        low.addStretch(1)
        pos=host.count()
        for i in range(host.count()):
            if host.itemAt(i).layout() is self.ui.horizontalLayout_37:
                pos=i+1
                break
        host.insertWidget(pos,row)
        row.hide()
        self.mcaElementsRowWidget=row
        from PyQt5.QtWidgets import QLabel
        lab=QLabel(self.ui.mcaTab)          # #656: the high-rate note, under the row, shown only on a busy scan
        lab.setObjectName('mcaPileupLabel')
        lab.setWordWrap(True)
        host.insertWidget(pos+1,lab)
        lab.hide()
        self.mcaPileupLabel=lab
        self.ui.imageListWidget.currentRowChanged.connect(self.mcaElementsPicked)

    def updateMcaElementsRow(self):
        """Show the row when the preference is on and the file has several elements; its boxes show the elements
        in use (this file's choice, else the Preferences'), its switches the saved state."""
        self.updateMcaPileupNote()
        row=getattr(self,'mcaElementsRowWidget',None)
        if row is None:
            return
        self.updateMcaElementsTab()
        self.updateMcaDataStrip()
        on=bool(self.prefs.get('mca_elements',False)) and bool(self.mcaElementsMulti)
        row.setVisible(on)
        if not on:
            return
        for key,c in self.mcaElementSwitches.items():
            c.blockSignals(True)
            c.setChecked(bool(self.mcaElementsView.get(key,self.MCA_ELEMENTS_VIEW[key])))
            c.blockSignals(False)

    def updateMcaPileupNote(self):
        """#656: the high-rate note under the elements row, shown where the listed scans' rate per detector element
        reaches lss_core.pileup.NOTE_RATE_CPS at some point: its one line on show, its why in the tooltip (rule 9),
        and once in the Messages pane. The numbers are the core's (lss_core.pileup.note_for_spectra of the listed MCA
        files' per-element data, every point, the elements in use), as the Experiment layout's Fluorescence page
        (expgui.fluo.pileup_note). The files are read per element whatever the preference 'mca_elements' (#421)."""
        lab=getattr(self,'mcaPileupLabel',None)
        if lab is None:
            return
        from lss_core import pileup
        note=None
        cache=getattr(self,'mcaElementsCache',None) or {}
        files=[cache[f][1][2] for f in getattr(self,'mcaFileNames',None) or []
               if f in cache and cache[f][1][2] is not None]
        if files:
            try:
                note=pileup.note_for_spectra(files,elements=list(self.mcaChannels()) or None)
            except (ValueError,IndexError,KeyError):
                note=None
        self.mcaPileupNote=note
        self.mcaFitSetupPileupRefresh()        # #421: the Fit setup says what the next Fit lines does with these files
        lab.setText(note.text if note is not None else '')
        lab.setToolTip(note.tooltip if note is not None else '')
        lab.setVisible(note is not None)
        if note is not None:
            key=(getattr(self,'specFileName',None),tuple(getattr(self,'selectedScanNums',None) or ()),
                 tuple(self.mcaChannels()))
            seen=getattr(self,'mcaPileupNoted',set())
            if key not in seen:
                seen.add(key)
                self.mcaPileupNoted=seen
                self.notify(note.text,title='Pile-up',level='info')

    def mcaElementsViewOn(self):
        """The element views are in force: the preference is on and the file has several elements (the row shows)."""
        return bool(self.prefs.get('mca_elements',False)) and bool(getattr(self,'mcaElementsMulti',False))

    def mcaElementsSwitched(self,key,on):
        """One of the row's switches was clicked: only what it affects is drawn again, from what is kept (no fit is
        run). Elements: the spectra overlay and the result pane; the others: the result pane."""
        self.mcaElementsView[key]=bool(on)
        self.mcaElementsSettled=True
        self.mcaElementsRedraw(spectra_too=key=='show_elements')

    def mcaElementsRedraw(self,spectra_too=False):
        """The per-element views drawn again from what is kept (no fit is run): the result pane, keeping the user's
        zoom, and with ``spectra_too`` the spectra panel's overlay of the picked point's elements."""
        if not self.mcaElementsViewOn():
            return
        if spectra_too and getattr(self,'mcaDrawn',None):     # on or off: the overlay drawn again or taken away
            self.mcaPlotSettings(view='keep')
        if len(getattr(self,'mcaIntData',None) or [])>0:
            ax=self.ui.mcaIntPlotMplWidget.canvas.ax
            zoom=(ax.get_xlim(),ax.get_ylim(),ax.get_autoscalex_on(),ax.get_autoscaley_on())
            self.updateMcaIntPlot()
            ax=self.ui.mcaIntPlotMplWidget.canvas.ax
            if not zoom[2]:                         # the user's zoom stays (as for a change of line weight)
                ax.set_xlim(zoom[0])
            if not zoom[3]:
                ax.set_ylim(zoom[1])
            if not (zoom[2] and zoom[3]):
                self.ui.mcaIntPlotMplWidget.canvas.draw()

    def mcaElementsPicked(self,_row=None):
        """The list's current spectrum changed: with Elements on, its seven are drawn on the spectra panel."""
        if self.mcaElementsViewOn() and self.mcaElementsView.get('show_elements') and getattr(self,'mcaDrawn',None):
            self.mcaPlotSettings(view='keep')

    def mcaElementPicked(self):
        """The spectrum number whose elements the overlay shows: the list's current one when it is selected, else the
        first selected."""
        sel=list(getattr(self,'selectedMcaScanNums',None) or [])
        row=self.ui.imageListWidget.currentRow()
        return row if row in sel else (sel[0] if sel else None)

    def mcaElementsOverlay(self,spectra):
        """(spectra, extra fit curves) with the picked spectrum's seven elements drawn when Elements is on: the picked
        point's sum is drawn black (its dict gets a colour), its elements are curves in ELEMENT_COLOURS beside the fits,
        so the spectra's own count, and with it the panel's DETAIL_MAX and WIDE_MAX logic, is unchanged. The other
        points show their sums as before."""
        if not (self.mcaElementsViewOn() and self.mcaElementsView.get('show_elements')):
            return spectra,[]
        n=self.mcaElementPicked()
        ent=(getattr(self,'mcaElementSpectra',None) or {}).get(n)
        sel=list(self.selectedMcaScanNums)
        if ent is None or n not in sel or len(spectra)!=len(sel):
            return spectra,[]
        chosen=self.mcaChannels()
        elements=sorted(e for e in ent[0].elements if not chosen or e in chosen)
        series=self.mcaElementsSeries([n],[ent],elements)
        fact=(getattr(self,'mcaPlotFactors',None) or {}).get(n,1.0)
        extra=[]
        for e in elements:
            s=(series.get(e) or [None])[0]
            if s is None:
                continue
            extra.append(dict(x=s[:,0]*self.mcaScale,y=fact*s[:,1],colour=plotstyle.ELEMENT_COLOURS[e-1],style='-',
                              width=1.0,name='element %d' % e,legend=True,z=2.4,key=(n,'element',e)))
        out=list(spectra)
        k=sel.index(n)
        out[k]=dict(out[k],colour='#000000')
        return out,extra

    def mcaElementsMethodText(self):
        """The method of the per-element results kept (the fit code's, as it names itself), or ''."""
        d=getattr(self,'mcaElementsData',None)
        return d.method if (d is not None and self.mcaElementsViewOn()) else ''

    def mcaElementsPoint(self,n,strip=False):
        """What the Elements page shows of spectrum ``n``: dict(series={element: (x keV, y, sigma) as the window
        normalises it}, each={element: I, dI, flag, centre_offset, summing_cost}, combined={I, dI}), from
        mcaElementsData; None where there are no per-element results for it, or they are not of spectrum ``n`` as it
        is now (mcaElementsStale)."""
        d=getattr(self,'mcaElementsData',None)
        ent=(getattr(self,'mcaElementSpectra',None) or {}).get(n)
        if d is None or ent is None or self.mcaElementsStale(n)!='':
            return None             # kept for other spectra: the page says so (mcaElementsStale), it draws nothing
        if not np.any(np.isclose(d.frame,n+1)):
            return None             # no point of it: the series are not read (lss_core.fitlines.elements_point)
        series={e:v[0] for e,v in self.mcaElementsSeries([n],[ent],list(d.elements)).items() if v[0] is not None}
        return fitlines.elements_point(d,n,series,strip)

    def mcaElementsTip(self,i,paired=False):
        """Row ``i``'s per-element words for the result list's tooltip: the fit code's flags of each element at that point
        and the summing cost, or '' where there are no per-element results for the row. ``paired``: the result
        ``mcaElementsPaired()`` gives now when the view is on (None when off), as updateMcaInt passes it once for every
        row (#743: finding it again for each row digested every spectrum each time, which grows as the square of the
        rows and froze the window for over a second on a real seven-element scan); False: find it here."""
        d=paired if paired is not False else (self.mcaElementsPaired() if self.mcaElementsViewOn() else None)
        if d is None or i>=len(d.frame):
            return ''
        lines=['Per-element fits, method: %s' % d.method]
        for e in d.elements:
            words=d.each[e].get('words')
            w=list(words[i]) if words is not None and i<len(words) else []
            if w:
                lines.append('element %d: %s' % (e,'; '.join(w)))
        pw=getattr(d,'point_words',None)
        if pw is not None and i<len(pw) and pw[i]:
            lines.append('the sum (the fit code\'s free fit): %s' % '; '.join(pw[i]))
        if len(lines)==1:
            lines.append('no element flagged')
        cost=d.each[d.elements[0]]['summing_cost'][i] if d.elements else np.nan
        if np.isfinite(cost):
            lines.append('summing cost %.3g (the reduced \u03c7\u00b2 excess of the sum minus that of the elements)' % cost)
        return '\n'.join(lines)

    def drawMcaElementsInt(self,iax):
        """The integrated pane's per-element curves (preference mca_elements): the combined result as hollow points,
        the elements as thin markerless lines, each by its switch, and under it, with Ratio on, each element's I over
        the sum's (a second axes sharing x). Everything is drawn from mcaElementsData and mcaIntData; no fit runs."""
        canvas=self.ui.mcaIntPlotMplWidget.canvas
        d=self.mcaElementsPaired() if self.mcaElementsViewOn() else None
        v=self.mcaElementsView
        low=canvas.lower_axes(d is not None and v['show_ratio'])
        why=''
        if d is None and self.mcaElementsViewOn() and getattr(self,'mcaElementsData',None) is not None:
            why=self.mcaElementsStale() or ('the result rows on show are of another sum (another SPEC file, other '
                                            'scans or other points)')
            iax.text(0.99,0.01,self.MCA_ELEMENTS_AGAIN,transform=iax.transAxes,ha='right',va='bottom',
                     fontsize='x-small',color='0.4')
        if why or getattr(self,'mcaElementsIntTip',False):     # only touched with the per-element views in use
            canvas.setToolTip(self.mcaElementsStaleTip(why) if why else '')
            self.mcaElementsIntTip=bool(why)
        if d is None:
            return
        x=(d.frame,d.q,d.energy)[min(self.ui.mcaXAxisComboBox.currentIndex(),2)]
        if v['show_combined']:
            V.points(iax,x,d.combined_I,d.combined_dI,k=0,label='combined',fmt='D',mfc='none')
        if v['show_elements']:
            for e in d.elements:
                if np.isfinite(d.each[e]['I']).any():
                    V.points(iax,x,d.each[e]['I'],None,colour_=plotstyle.ELEMENT_COLOURS[e-1],joined=True,markers=False,
                             lw=plotstyle.CURVE_LW,label='element %d' % e)
        if low is None:
            return
        # over the sum fitted the same way as the elements (the fit code's free fit of the sum); Fit lines' sum only for
        # a result saved without it
        S,dS=d.total_I,d.total_dI
        title=d.method
        if S is None or not np.isfinite(S).any():
            rows=np.array(self.mcaIntData,float)
            S,dS=rows[:,3],rows[:,4]
            title=d.method+'; over Fit lines\' sum (the free sum was not saved)'
        for e in d.elements:
            g=d.each[e]
            with np.errstate(all='ignore'):
                r=g['I']/S
                dr=np.abs(r)*np.hypot(g['dI']/g['I'],dS/S)
            if np.isfinite(r).any():     # quadrature, as if independent: the element is part of the sum, so it runs high
                V.points(low,x,r,dr,colour_=plotstyle.ELEMENT_COLOURS[e-1],label='element %d' % e)
        low.set_xlabel(iax.get_xlabel())
        iax.set_xlabel('')
        low.set_ylabel('element / sum')
        handles,labels=low.get_legend_handles_labels()
        if handles:
            low.legend(handles,labels,ncol=len(labels),frameon=False,fontsize='x-small',loc='best',
                       title=title,title_fontsize='x-small')

    def mcaElementsTabsOn(self):
        """The element sub-tabs (Elements, Element checks, Compare presets) are shown: the file has several elements.
        With the per-element fits off (the preference) they stay, and say so (mcacheck.ELEMENTS_OFF; #738, the owner's
        spec of 2026-12-17: the switch no longer hides them)."""
        return bool(getattr(self,'mcaElementsMulti',False))

    def updateMcaElementsTab(self):
        """The Fit check's 'Elements' sub-tab (mcacheck.ELEMENTS): made when first needed, shown while the file has
        several elements (mcaElementsTabsOn), the per-element fits on or off."""
        import mcacheck
        tabs=getattr(self,'mcaSubTabs',None)
        if tabs is None:
            return
        on=self.mcaElementsTabsOn()
        ent=getattr(self,'mcaElementsPage',None)
        # added after every mcacheck.LAYOUTS page, never between them (the order the user knows; mcaCheckShown finds a
        # page by its widget)
        if on and ent is None:
            ent=self.mcaElementsPage=self.makeMcaCheckPage(tabs,mcacheck.ELEMENTS)
        if ent is not None:
            tabs.setTabVisible(tabs.indexOf(ent['page']),on)
        # the 'Element checks' sub-tab (#570 meta tabs, views.mcameta): after the Elements page, for the same reason,
        # and shown exactly when it is
        meta=getattr(self,'mcaMetaPage',None)
        if on and meta is None:
            from PyQt5.QtWidgets import QComboBox
            from views import mcameta as metaview
            from views import mcacompare as cview
            sel=self.mcaMetaPresetCombo=QComboBox()        # whose per-element fits the pages read (#636 §4)
            sel.setObjectName('mcaMetaPresetComboBox')
            sel.addItem(cview.SELECTOR_FIT_LINES,None)
            addendumtip.tip(sel,cview.SELECTOR_TIP,'exp.fluo.meta-preset')
            sel.currentIndexChanged.connect(lambda _k:self.mcaCheckChanged())
            meta=self.mcaMetaPage=self.makeMcaCheckPage(tabs,metaview.ELEMENT_CHECKS[0],pages=metaview.ELEMENT_CHECKS,
                                                       name=metaview.NAME,tip=metaview.TIP,
                                                       page_tip=metaview.PICK_TIP,point=False,widgets=(sel,),
                                                       key=metaview.TIP_KEY,page_key='exp.fluo.meta-page')
            self.mcaCompareFillSelector()
        if meta is not None:
            tabs.setTabVisible(tabs.indexOf(meta['page']),on)
        # the 'Compare presets' sub-tab (#636 §4; it replaced #577's Alternative fits): after Element checks, shown
        # exactly when it is; its list and reference pick what is compared, "Compare" runs the fit code's compare
        cmp=getattr(self,'mcaComparePage',None)
        if on and cmp is None:
            cmp=self.mcaComparePage=self.makeMcaComparePage(tabs)
        if cmp is not None:
            tabs.setTabVisible(tabs.indexOf(cmp['page']),on)

    def mcaElementsPanelClicked(self,e,ev):
        """A click on one panel of the Elements page opens that element's spectrum in (b) of the Fit check (the sum's
        panel opens the sum's own fit)."""
        name=None
        for k,ax in e['axes'].items():
            if ev.inaxes is ax:
                name=k.split('_')[0]            # 'e3' and 'e3_pulls' are element 3's panel
        if name is None:
            return
        self.mcaCheckElement=int(name[1:]) if name[0]=='e' and name[1:].isdigit() else None
        # #743 ruling 2: the element (b) shows while the elements come; a spectrum picked keeps it, the sum's panel
        # clicked lets the element with the most counts be shown again, another file forgets it
        self.mcaCheckElementClicked=self.mcaCheckElement
        first=self.mcaCheckPages[0]
        first['dirty']=True
        tabs=self.mcaSubTabs
        i=tabs.indexOf(first['page'])
        if tabs.currentIndex()!=i:
            tabs.setCurrentIndex(i)           # shown: drawn from the state, which carries the element
        else:
            self.mcaCheckRefresh()

    def mcaElementsBoxChanged(self,*_):
        """The Data strip's ticks (#570, in the strip since #738): with the per-element fits on, this file's own
        choice (kept in its workbook); off, the Preferences' elements to sum (mca_channels), as Preferences sets
        them. All the elements present ticked is all ([]; views.mcadatastrip.elements_choice, the rule Fit setup's
        "Default for new files" shares)."""
        from views.mcadatastrip import elements_choice
        chosen=elements_choice([k for k,b in enumerate(self.mcaElementBoxes,1) if b.isChecked()],self.mcaElementsAvail)
        if self.prefs.get('mca_elements',False):
            self.setMcaElementsChosen(chosen)
        else:
            self.setPreference('mca_channels',chosen)

    def mcaDefaultElementsChosen(self,chosen):
        """m01 a2 (the owner, 2026-12-20): Fit setup's "Default for new files" was ticked: the preference mca_channels,
        the elements a newly opened file starts with when its workbook holds no choice of its own. With the per-element
        fits on, the open file keeps the sum it shows: a file with no choice of its own holds the default it opened with
        (``mcaElementsDefaultAtOpen``, in memory only: no choice is made for it, none saved), so nothing is summed,
        drawn or shown again (the Fit setup sub-tab is not refreshed: only this row shows the default). With them off
        the file has no choice of its own: the Data strip's ticks are this default, and follow it."""
        on=bool(self.prefs.get('mca_elements',False))
        if on and getattr(self,'mcaElementsChosen',None) is None and getattr(self,'specFileName',None) and \
                getattr(self,'mcaElementsDefaultAtOpen',None) is None:
            self.mcaElementsDefaultAtOpen=self.mcaChannelsPreference()
        was=getattr(self,'mcaFitSetupWriting',False)
        self.mcaFitSetupWriting=was or on
        try:
            self.setPreference('mca_channels',list(chosen))
        finally:
            self.mcaFitSetupWriting=was
        tab=getattr(self,'mcaFitSetup',None)
        if tab is not None:
            tab.set_default_elements(self.mcaChannelsPreference())     # none ticked is all, and shown so

    # ---- #738: the MCA tab's Data strip (views.mcadatastrip) ----

    def setupMcaDataStrip(self):
        """#738 (B1a; the owner's spec of 2026-12-17): the Data strip, built here and placed above the MCA sub-tabs
        by setupMcaSubTabs. It takes in the normalisation combo and the calibration row (the same widgets, so every
        reader of them reads them still), and holds the seven element ticks, All and Centre, the MCA's own monitor
        rule (the preference monitor_doubt_mca) and the absorber model, shown."""
        from views.mcadatastrip import McaDataStrip
        u=self.ui
        strip=McaDataStrip(u.mcaTab,adopt=dict(norm=u.mcaNormComboBox,norm_label=u.label_34,
                                               calib_check=u.mcaCalibCheckBox,con=u.mcaCalibConLineEdit,
                                               lin=u.mcaCalibLinLineEdit,qua=u.mcaCalibQuaLineEdit,
                                               calib_labels=[u.label,u.label_2,u.label_3]))
        self.mcaDataStrip=strip
        self.mcaElementBoxes=strip.elementBoxes
        strip.elementsChosen.connect(lambda _c:self.mcaElementsBoxChanged())
        strip.changed.connect(self.mcaDataChanged)
        strip.absorbersClicked.connect(self.showPreferences)
        k=strip.monitorRule.findData(int(prefs_store.monitor_doubt_mca(self.prefs)['level']))
        strip.monitorRule.blockSignals(True)
        strip.monitorRule.setCurrentIndex(max(0,k))
        strip.monitorRule.blockSignals(False)
        strip.elementsGroup.hide()

    def updateMcaDataStrip(self):
        """The strip as the file in hand is: its ticks (shown for a file of several elements, whatever the
        preference: the elements summed), what it knows of the file (pinned.FileFacts), the absorber model."""
        strip=getattr(self,'mcaDataStrip',None)
        if strip is None:
            return
        from lss_core.fitcore import pinned
        avail=tuple(getattr(self,'mcaElementsAvail',()) or ())
        multi=bool(getattr(self,'mcaElementsMulti',False))
        strip.elementsGroup.setVisible(multi)
        strip.show_elements(self.mcaChannels(),avail)
        scans=getattr(self,'selectedScanNums',None) or []
        det=self.specPar.get(scans[0],{}).get('Detector','') if scans and getattr(self,'specPar',None) else ''
        ident=('%d-element %s' % (len(avail),det)).strip() if avail else str(det or '')
        strip.set_file_facts(pinned.FileFacts(elements_present=avail,detector_id=ident))
        strip.absorbers_text(self.absorberText())

    def mcaDataChanged(self):
        """A value of the Data strip changed: the MCA monitor rule's level is kept (the preference
        monitor_doubt_mca); the normalisation and the calibration are the window's own widgets, which redraw."""
        strip=getattr(self,'mcaDataStrip',None)
        if strip is None:
            return
        lvl=strip.values()['monitor_rule']
        if lvl!=prefs_store.monitor_doubt_mca(self.prefs)['level']:
            self.setPreference('monitor_doubt_mca',int(lvl))

    def mcaDataValues(self):
        """The Data strip's values as the presets' strip.* rows store them (views.mcadatastrip.McaDataStrip.values):
        elements and calibration from file or pinned, the normalisation's name, the MCA monitor rule's level."""
        strip=getattr(self,'mcaDataStrip',None)
        return strip.values() if strip is not None else None

    def setMcaElementsChosen(self,chosen):
        """This file's own selection of elements ([]: all present); the spectra are summed again from those read."""
        self.mcaElementsChosen=[int(c) for c in chosen]
        self.mcaElementsSettled=True
        self.mcaRebuildSpectra()

    def mcaRebuildSpectra(self):
        """The spectrum list built again for the elements now chosen (as Preferences' ``mca_channels`` does)."""
        scans=getattr(self,'selectedScanNums',None) or []
        if scans and self.specPar.get(scans[0],{}).get('Detector')=='Vortex' and getattr(self,'mcafhead',None):
            self.forgetImageSelection()
            self.ui.imageListWidget.blockSignals(True)
            self.ui.imageListWidget.clear()
            self.ui.imageListWidget.blockSignals(False)
            self.updateMcaImageList()
        else:
            self.updateMcaElementsRow()

    def mcaElementsPreferenceChanged(self):
        """The preference was switched: the sums as the choice now says, the row shown or hidden. Turned on with a
        file open, the file's saved 'mca_elements' Settings (its selection and switches) and its last per-element
        result come back, as when the file is opened with the preference on; turned off, what was read for the
        elements is let go."""
        if not self.prefs.get('mca_elements',False):
            self.mcaElementsDefaultAtOpen=None      # off, the file sums the default as it is now (m01 a2)
            self.mcaElementsData=None
            self.forgetMcaCompare()
            self.mcaElementsCache={}        # every listed file's Data, Par and ElementSpectra
            self.mcaElementSpectra={}
            self.mcaElementsFiles=[]
        else:
            if not getattr(self,'mcaElementsSettled',False):     # nothing of this file's own chosen in this session
                saved=self.savedMcaElementsSettings()
                if saved:
                    self.applyMcaElementsSettings(saved)
            if getattr(self,'mcaElementsData',None) is None:
                self.restoreMcaElementsData()
        self.mcaRebuildSpectra()
        self.updateMcaElementsRow()
        if not self.prefs.get('mca_elements',False):        # the views go: no ratio panel, element curves or black sum
            if len(getattr(self,'mcaIntData',None) or [])>0:
                self.updateMcaIntPlot()
            else:
                self.ui.mcaIntPlotMplWidget.canvas.lower_axes(False)
            if getattr(self,'mcaDrawn',None):
                self.mcaPlotSettings(view='keep')
        self.mcaCheckChanged()          # the element sub-tabs stay either way (#738): the one on show says which

    def mcaElementsSettings(self):
        """The row's state as the workbook's 'mca_elements' Settings: the file's own selection (None: none) and the
        four switches."""
        return dict(elements=None if self.mcaElementsChosen is None else list(self.mcaElementsChosen),
                    **{k:bool(v) for k,v in self.mcaElementsView.items()})

    def applyMcaElementsSettings(self,section):
        ch=section.get('elements')
        self.mcaElementsChosen=None if ch is None else [int(c) for c in ch]
        for k in self.MCA_ELEMENTS_VIEW:
            if k in section:
                self.mcaElementsView[k]=bool(section[k])
        self.mcaElementsSettled=True
        self.updateMcaElementsRow()

    def savedMcaElementsSettings(self):
        """The open file's saved 'mca_elements' Settings, as opening it restores them (restoreWorkbookSettings: not
        with the preference restore_workbook_settings off); {} for none."""
        if not bool(self.prefs.get('restore_workbook_settings',True)) or not getattr(self,'specFileName',None):
            return {}
        try:
            sec=workbookmod.read_settings(self.workbookPath()).get('mca_elements')
        except Exception:
            self.log.info('per-element Settings not read',exc_info=True)
            return {}
        return dict(sec) if isinstance(sec,dict) else {}

    MCA_ELEMENTS_AGAIN='fit lines again for these spectra'     # as mcacheck.AGAIN says it on the Elements page

    def mcaElementsStaleTip(self,why):
        return ('The per-element fits kept are not of the spectra on show: %s. Fit lines again, with the per-element '
                'fits on, for these spectra.' % why)

    def mcaElementsInUse(self):
        """The detector elements the sums and the per-element fits use now: those present in the listed files that
        the choice keeps (this file's own, else the Preferences'; none chosen: all)."""
        chosen=self.mcaChannels()
        return tuple(e for e in sorted(getattr(self,'mcaElementsAvail',None) or ()) if not chosen or e in chosen)

    def mcaElementsDigest(self,n):
        """The digest of spectrum ``n`` as on show (nomMcaData), or None where it is not."""
        d=getattr(self,'nomMcaData',None)
        d=d.get(n) if isinstance(d,dict) else None
        return None if d is None else mcaelements_store.spectrum_digest(d)

    def mcaElementsKeyOf(self,nums):
        """The key of a per-element result made now of spectra ``nums`` (mcaelements_store.make_key)."""
        return mcaelements_store.make_key(getattr(self,'specFileName',None),
                                          sorted(int(s) for s in (getattr(self,'selectedScanNums',None) or [])),
                                          self.mcaElementsInUse(),{n+1:self.mcaElementsDigest(n) for n in nums})

    def mcaElementsStale(self,n=None,kept=None):
        """'' when the per-element result kept (mcaElementsData) is of what is selected now: the same SPEC file, the
        same scans, the same elements in use, and spectrum ``n`` (None: every spectrum it was made of) the same values
        as when it was made, as mcaFitsCurrent asks of the sum's fits. Else why not, in words for a tooltip; None when
        no result is kept. ``kept``: another result keyed the same way (mcaElementsKeyOf), in place of
        mcaElementsData: the comparison of presets (#636, the MCA fit options as presets)."""
        d=kept if kept is not None else getattr(self,'mcaElementsData',None)
        if d is None:
            return None
        key=getattr(d,'key',None)
        if not key:
            return 'it was kept without a record of the spectra it was made of'
        if key.get('spec')!=getattr(self,'specFileName',None):
            return 'it is of another SPEC file'
        scans=sorted(int(s) for s in (getattr(self,'selectedScanNums',None) or []))
        if list(key['scans'])!=scans:
            return 'it is of scans %s, not of the scans selected now (%s)' % (listText(key['scans']),
                                                                              listText(scans) if scans else 'none')
        now=list(self.mcaElementsInUse())
        if list(key['elements'])!=now:
            return 'it is of elements %s, not of the elements in use now (%s)' % (listText(key['elements']),
                                                                                  listText(now) if now else 'none')
        for f in ([n+1] if n is not None else sorted(key['spectra'])):
            want=key['spectra'].get(f)
            if want is None:
                return 'spectrum %d was not fitted with it' % f
            got=self.mcaElementsDigest(f-1)
            if got is None:
                return 'spectrum %d is not selected now' % f
            if got!=want:
                return ('spectrum %d has changed since (the monitor, the calibration, an absorber or gain setting, or '
                        'the elements summed)' % f)
        return ''

    def noteMcaIntOrigin(self,scans=False):
        """The sum's rows (mcaIntData) were made anew: of the open SPEC file and ``scans`` (default: those selected;
        None: not known, so that no per-element result pairs with them). mcaElementsPaired reads it. New rows name no
        main result (#739 step 9: Fit lines names it after this) and are not Combined's."""
        self.mcaMainResult=None
        self.mcaMainCombined=False
        self.mcaMainWhy=''
        if scans is False:
            scans=getattr(self,'selectedScanNums',None) or []
        self.mcaIntOrigin=(getattr(self,'specFileName',None),
                           None if scans is None else tuple(sorted(int(s) for s in scans)))

    def mcaElementsPaired(self):
        """mcaElementsData, when it is of what is selected now (mcaElementsStale) and of the sum in memory: the rows
        of mcaIntData were made of the same SPEC file and scans (noteMcaIntOrigin) and hold the same frames in the same
        order. Else None, so that a view, a save or an export never puts a sum and elements of different spectra side
        by side."""
        d=getattr(self,'mcaElementsData',None)
        rows=getattr(self,'mcaIntData',None)
        if d is None or rows is None or len(rows)!=len(d.frame) or self.mcaElementsStale()!='':
            return None
        if getattr(self,'mcaIntOrigin',None)!=(d.key.get('spec'),tuple(d.key['scans'])):
            return None
        try:
            ok=np.allclose([float(r[0]) for r in rows],d.frame)
        except (TypeError,ValueError,IndexError):
            ok=False
        return d if ok else None

    def mcaChannelsPreference(self):
        """The Preferences' elements to sum (the global default, whatever this file's own selection is)."""
        return [int(c) for c in self.prefs.get('mca_channels',[]) if isinstance(c,int) and not isinstance(c,bool)]

    def forgetMcaElements(self):
        """The per-element results no longer go with the integrals (a new sum, a merge, a deleted row); nor does the
        comparison of presets (#636, the MCA fit options as presets), which is compared with those integrals."""
        if self.prefs.get('mca_elements',False):
            self.mcaElementsData=None
            self.mcaFitSetupPileupRefresh()     # #421: the scan's own tau goes with the elements it was read from
        self.forgetMcaCompare()

    def forgetMcaCompare(self):
        """No comparison kept (#636 §4): a new file, a new Fit lines or sum, or the preference off."""
        self.mcaCompareData=None            # lss_core.mcacompare.CompareData, kept in memory only
        if getattr(self,'mcaMetaPresetCombo',None) is not None:
            self.mcaCompareFillSelector()

    def mcaElementsPlan(self,nums):
        """(per spectrum (ElementSpectra, point), the elements to fit) for Fit lines of spectra ``nums``, or None
        where the preference is off or a spectrum has no per-element data (a single-element file)."""
        if not self.prefs.get('mca_elements',False) or not nums:
            return None
        ents=[(getattr(self,'mcaElementSpectra',None) or {}).get(n) for n in nums]
        if any(e is None for e in ents):
            return None
        chosen=self.mcaChannels()
        elements=sorted({e for es,_p in ents for e in es.elements if not chosen or e in chosen})
        return (ents,elements) if elements else None

    def mcaElementNorm(self,n):
        """What spectrum ``n``'s elements are normalised with, as the window normalises the sum's
        (updateMcaPlotData): (monitor counts, absorber factor, gain factor, error model), or None with no monitor
        (lss_core.fitlines.elements_series does the arithmetic, #399)."""
        if self.mcaMonitor()=='None':
            return None
        monitor=self.mcaMonitor()
        mon=self.mcaData[n][monitor]
        a=self.mcaAbsorberFactor(n)
        try:
            r=float(mon)/float(self.mcaPar[n]['Time'][1])
        except (KeyError,IndexError,TypeError,ValueError,ZeroDivisionError):
            r=None
        g=self.monitorGainFactor(self.mcaScanOf.get(n),monitor,rate=r)
        return (mon,a,g,self.errorModel)

    def mcaElementsDtFactors(self,nums,ents,elements):
        """{element: [the Xspress3's dead-time factor f per spectrum, NaN where the element is absent]} for the
        elements' own fits (moved to lss_core.fitlines, #399)."""
        return fitlines.elements_dt_factors(ents,elements)

    def mcaElementsSeries(self,nums,ents,elements):
        """{element: [series per spectrum, None where the element is absent]} for the elements' own fits. The
        calibration is the element's own (#@CALIB) when the tab's Calib box is ticked, else the typed one. An
        element whose spectra do not share an energy axis cannot be fitted as one series: left out, and said
        (the arithmetic moved to lss_core.fitlines.elements_series, #399)."""
        typed=None
        if self.ui.mcaCalibCheckBox.checkState()==0:
            typed=tuple(float(t.text()) for t in (self.ui.mcaCalibConLineEdit,self.ui.mcaCalibLinLineEdit,
                                                  self.ui.mcaCalibQuaLineEdit))
        spectra,dropped=fitlines.elements_series(ents,elements,[self.mcaPar[n] for n in nums],
                                                 lambda i: self.mcaElementNorm(nums[i]),typed)
        for e in dropped:
            self.notify(fitlines.ELEMENT_AXES % e,title='Fit lines')
        return spectra

    def mcaElementsRows(self,fit,nums,pileup=None):
        """(the sum's fit as Fit lines uses it, mcaElementsData) from the per-element fit fit of spectra
        nums. The only place the window reads an ElementsFit (lss_core.mcaelements_fit, the fit code's method): storage,
        exports and views read mcaElementsData (lss_core.mcaelements_store.ElementsData). Moved to
        lss_core.fitlines.elements_rows (#399)."""
        total,data,notice=fitlines.elements_rows(fit,nums,[self.mcaPar[n] for n in nums],pileup=pileup)   # #421
        if notice:
            self.notify(notice,title='Fit lines')
        return total,data

    def mcaElementsCommand(self):
        return fitlines.elements_command(getattr(self,'command',''),self.mcaElementsData,extra=self.mcaUsedExtra())

    def mcaUsedPreset(self):
        """The preset the last Fit lines used (#636), else the window's."""
        return (getattr(self,'mcaLinesFit',None) or {}).get('preset') or self.mcaPreset

    def mcaUsedExtra(self):
        """The per-element options of the preset the fit used, not of the panel's state now."""
        return mcapresets.to_legacy(self.mcaUsedPreset())[2]

    def mcaExportElements(self,stem):
        """_flu_combined.txt and _flu_elements.txt beside _flu.txt, when Fit lines made per-element results; the
        paths written."""
        d=self.mcaElementsPaired()
        if not self.prefs.get('mca_elements',False) or d is None:
            return []
        x=('frame','qz','energy')[min(self.ui.mcaXAxisComboBox.currentIndex(),2)]
        cmd=str(getattr(self,'command',''))
        paths=[]
        for end,make in (('_flu_combined.txt',mcaelements_store.combined_text),
                         ('_flu_elements.txt',mcaelements_store.elements_text)):
            with open(stem+end,'w') as f:
                f.write(make(d,x,cmd))
            paths.append(stem+end)
        return paths

    def saveMcaElementsToWorkbook(self,scans,note=''):
        """The per-element result to the workbook (kind 'fluorescence elements'; the item: lss_core.fitlines.
        elements_item, #399)."""
        with heartbeat.section('Save: per-element item built'):
            item=fitlines.elements_item(self.mcaElementsData,scans,getattr(self,'command',''),extra=self.mcaUsedExtra(),
                                        preset=self.mcaUsedPreset())
        return self.saveToWorkbook('fluorescence elements',[item],auto=getattr(self,'autoSaving',False),note=note)

    def restoreMcaElementsData(self):
        """Opening a SPEC file brings back the last per-element result saved in its workbook (preference on). It is
        drawn, exported and saved again only while it is of what is selected now and pairs with the sum in memory (the
        same SPEC file, scans and frames: mcaElementsPaired); the sum itself is not restored."""
        if not self.prefs.get('mca_elements',False) or not getattr(self,'specFileName',None):
            return
        try:
            if 'mca_elements' not in workbookmod.read_settings(self.workbookPath()):
                return
            wb=self.openWorkbook()
            rows=wb.results(kind='fluorescence elements')
            if not rows:
                return
            r=rows[-1]
            st=json.loads(r.get('settings') or '{}')
            d=mcaelements_store.from_long(wb.data(r['id']),st.get('method',''),st.get('notes'),st.get('sum_free'))
            d.key=mcaelements_store.key_from_settings(st.get('key'),self.specFileName)   # None: never drawn or saved
            self.mcaElementsData=d
        except Exception:
            self.log.info('per-element results not restored',exc_info=True)

    def mcaChannels(self,available=None):
        """Elements of a multi-element fluorescence detector to sum (empty: all). With the per-element fits on, this
        file's own selection (#570), else the default it opened with where Fit setup's "Default for new files" has been
        ticked since (m01 a2), else the default (mca_channels). A default is cut to the elements the file has
        (``available``, else the ones listed last): where it names none of them, all of the file's are summed, said
        once in the Messages pane; mca_channels itself keeps what was ticked, for other files."""
        on=self.prefs.get('mca_elements',False)
        own=on and self.mcaElementsChosen is not None
        held=getattr(self,'mcaElementsDefaultAtOpen',None)
        ch=self.mcaElementsChosen if own else (held if on and held is not None else self.prefs.get('mca_channels',[]))
        ch=[int(c) for c in ch if isinstance(c,int) and not isinstance(c,bool)]
        avail=set(int(e) for e in (available if available is not None else getattr(self,'mcaElementsAvail',()) or ()))
        if own or not ch or not avail:
            return ch
        kept=[c for c in ch if c in avail]
        if not kept:
            noted=self.__dict__.setdefault('mcaChannelsNoted',set())
            key=(getattr(self,'specFileName',None),tuple(ch),tuple(sorted(avail)))
            if key not in noted:
                noted.add(key)
                self.notify('Fluorescence detector: this file has none of the default elements (%s), so all its '
                            'elements are summed' % ', '.join(map(str,ch)),title='Fluorescence detector',level='info')
        return kept

    BADGE_STYLE='QLabel { border: 1px solid #8a8f98; border-radius: 8px; padding: 0px 6px; }'
    BADGE_CHANGED_STYLE='QLabel { border: 1px solid #b35c00; border-radius: 8px; padding: 0px 6px; background: #fff1e0; }'

    def initStateBadges(self):
        """State badges at the right of the status bar (F85; owner, 2026-11-23,
        Q12): the settings that change numbers everywhere, as short labels
        with the detail in their tooltips (rule 9). A setting away from its
        default is drawn amber. Preferences > Display chooses on, on when not
        default, or off. Clicking a badge opens its setting."""
        self.initMessageRow()           # #301: the latest warning beside the badges
        self.badges={}
        for key in ('errors','norm','patch'):
            lab=QLabel(self.ui.statusBar)
            lab.setObjectName('%sBadgeLabel' % key)
            lab.setCursor(Qt.PointingHandCursor)
            lab.mousePressEvent=lambda ev,k=key: self.badgeClicked(k)
            self.ui.statusBar.addPermanentWidget(lab)
            self.badges[key]=lab
        self.initNormMenu()
        self.updateBadges()
        self.initReadOnlyLight()

    def initNormMenu(self):
        """The norm badge's menu (#292; the owner, 2026-11-30: "a clickable badge that makes the normalization
        options clearer to understand and accessible from anywhere"): the window-wide Monc normalisation (Monc
        or Monc Photons, the gain correction) and the SpecPlot's Normalize and per s, each with its tooltip."""
        from PyQt5.QtWidgets import QMenu, QAction, QActionGroup, QWidgetAction, QLabel
        menu=QMenu(self)
        menu.setObjectName('normMenu')
        menu.setToolTipsVisible(True)

        def header(text,tip,key=None):
            lab=QLabel(text)
            lab.setStyleSheet('QLabel { font-weight: bold; color: #555; padding: 4px 8px 2px 8px; }')
            if key:
                addendumtip.tip(lab,tip,key)
            else:
                lab.setToolTip(tip)
            act=QWidgetAction(menu)
            act.setDefaultWidget(lab)
            menu.addAction(act)

        def action(name,text,tip,slot,group=None,key=None):
            a=QAction(text,menu)
            a.setObjectName(name)
            a.setCheckable(True)
            if key:
                addendumtip.tip(a,tip,key)
            else:
                a.setToolTip(tip)
            if group is not None:
                group.addAction(a)
            a.triggered.connect(slot)
            menu.addAction(a)
            return a
        header('Monitor, on every tab','What every reduction divides by when it uses the Monc monitor; one setting for '
               'the whole window.','main.monitor-header')
        group=QActionGroup(menu)
        self.normMoncAction=action('normMoncAction','Monc','Divide by the Monc counts M (with the gain correction '
                                   'below). Default',lambda on: on and self.setMonitorPhotons(False),group)
        self.normPhotonsAction=action('normPhotonsAction','Monc Photons (per incident photon)',self.PHOTON_TIP,
                                      lambda on: on and self.setMonitorPhotons(True),group,key='main.norm-photons')
        self.normGainAction=action('normGainAction','Monc gain correction',self.GAIN_TIP,self.setMonitorGain,
                                   key='main.norm-gain')
        menu.addSeparator()
        header('SpecPlot','The SPEC plot only (its row at the top right of the SpecPlot tab)')
        self.normSpecAction=action('normSpecAction','Normalize',self.NORMALIZE_TIP,
                                   lambda on: self.ui.spNCheckBox.setChecked(on),key='specplot.normalize')
        self.normPerSecondAction=action('normPerSecondAction','per s',self.PER_SECOND_TIP,
                                        lambda on: self.spPerSecondCheckBox.setChecked(on),key='specplot.per-second')
        menu.aboutToShow.connect(self.syncNormMenu)
        self.normMenu=menu

    def syncNormMenu(self):
        """The menu shows the settings in use; the gain is part of Monc Photons, per s as on the SpecPlot."""
        self.normMoncAction.setChecked(not self.monitorPhotons)
        self.normPhotonsAction.setChecked(self.monitorPhotons)
        self.normGainAction.setChecked(self.monitorGain)
        self.normGainAction.setEnabled(not self.monitorPhotons)
        self.normGainAction.setText('Monc gain correction'+(' (part of Monc Photons)' if self.monitorPhotons else ''))
        self.normSpecAction.setChecked(self.ui.spNCheckBox.isChecked())
        self.syncSpecPerSecond()
        box=self.spPerSecondCheckBox
        self.normPerSecondAction.setChecked(box.isChecked())
        self.normPerSecondAction.setEnabled(box.isEnabled())
        self.normPerSecondAction.setText('per s'+('' if box.isEnabled() else ' (time divided out by Normalize)'))

    def showNormMenu(self):
        """The norm badge clicked: its menu, just above the badge, on whatever tab is showing."""
        from PyQt5.QtCore import QPoint
        lab=self.badges['norm']
        self.syncNormMenu()
        h=self.normMenu.sizeHint().height()
        self.normMenu.popup(lab.mapToGlobal(QPoint(0,-h)))

    def badgeStates(self):
        """badge -> (text, is the default, tooltip)."""
        budget=self.errorModeComboBox.currentIndex()==1
        default_errors=self.errorModel==errmod.DEFAULT
        mode=self.monitorMode()
        patch=str(self.prefs.get('ref_patch_method',reflectivity.DEFAULT_PATCH_METHOD))
        return {
            'errors':('budget errors' if budget else 'legacy errors',default_errors,
                      'Error model: %s (click for the Errors pane).' % self.errorModelShort()),
            'norm':({'photons':'/ Monc Photons','gain':'/ Monc / gain'}.get(mode,'/ Monc'),mode=='gain',
                    'Monitor normalisation for every tab: %s (click for the monitor menu)%s.'
                    % ({'photons':'per incident photon (Monc Photons, gain included)',
                        'gain':'Monc counts with the gain correction'}.get(mode,'Monc counts, no gain correction'),
                       '; this file records no Monc gain' if mode and getattr(self,'specFileName',None)
                       and not self.fileRecordsGain() else '')),
            'patch':('%s patch' % patch,patch==reflectivity.DEFAULT_PATCH_METHOD,
                     'Reflectivity patch method in use: %s fit (click for Preferences).' % patch),
        }

    def errorModelShort(self):
        """The error model in use, compact: what ``ErrorModel.describe()`` says, without the electronics' name."""
        m=self.errorModel
        if not m.budget:
            return 'legacy'
        mon=m.monitor
        if mon.kind=='gaussian':
            kind='Monc Gaussian sigma %.4g %%' % (100*mon.sigma)
        elif mon.kind=='student_t':
            kind='Monc Student t scale %.4g %%' % (100*mon.scale)
        else:
            kind='Monc counting'
        out='budget, %s' % kind
        if m.counting_scale!=1.0:
            out+=', counting x %g' % m.counting_scale
        if m.excess_fraction:
            out+=', + %g %%' % (100.0*m.excess_fraction)
        return out

    BADGE_ENTRIES={'errors':'main.error-badge','norm':'main.norm-badge','patch':'main.patch-badge'}

    def updateBadges(self):
        if not getattr(self,'badges',None):
            return
        mode=self.prefs.get('state_badges','on')
        for key,(text,default,tip) in self.badgeStates().items():
            lab=self.badges[key]
            lab.setText(text)
            addendumtip.tip(lab,tip,self.BADGE_ENTRIES[key])
            lab.setStyleSheet(self.BADGE_STYLE if default else self.BADGE_CHANGED_STYLE)
            lab.setVisible(mode=='on' or (mode=='when_not_default' and not default))

    def badgeClicked(self,key):
        if key=='errors':
            self.errorDock.show()
            self.errorDock.raise_()
        elif key=='norm':
            self.showNormMenu()
        else:
            self.showPreferences()

    def setPreference(self,key,value):
        """Keep a preference, act on it at once and save it (prefsdialog.set_preference, #465 plan 3)."""
        prefsdialog.set_preference(self,key,value)

    def setMonitorGain(self,on):
        """The gain correction on or off (the badge menu); with Monc Photons it stays on (photons include it)."""
        self.setMonitorMode(bool(on),self.monitorPhotons)

    def setMonitorPhotons(self,on):
        """Monc Photons on (per incident photon) or off (back to Monc, with the gain setting as it was)."""
        self.setMonitorMode(self.monitorGainChoice,bool(on))

    def monitorSourceChanged(self,combo):
        """A monitor list (SpecPlot's source, the MCA tab's) moved to Monc or Monc Photons: one window-wide
        setting, so the per-photon mode follows it (#292). Other monitors leave the setting as it is."""
        text=str(combo.currentText())
        if text==self.MONC_PHOTONS and not self.monitorPhotons:
            self.setMonitorPhotons(True)
        elif text=='Monc' and self.monitorPhotons:
            self.setMonitorPhotons(False)

    def syncMonitorSources(self):
        """The monitor lists on Monc or Monc Photons show the mode in use (without redrawing: the caller does)."""
        want=self.MONC_PHOTONS if self.monitorPhotons else 'Monc'
        for c in (self.ui.spNComboBox,self.ui.mcaNormComboBox):
            k=c.findText(want)
            if str(c.currentText()) in ('Monc',self.MONC_PHOTONS) and str(c.currentText())!=want and k>=0:
                c.blockSignals(True)
                c.setCurrentIndex(k)
                c.blockSignals(False)

    def monitorMode(self):
        """'photons', 'gain' or False: the Monc normalisation in use."""
        return 'photons' if self.monitorPhotons else ('gain' if self.monitorGain else False)

    def setMonitorMode(self,gain,photons):
        """The window-wide Monc normalisation: ``gain`` the gain correction (the user's choice, kept while
        ``photons``), ``photons`` per incident photon, which includes the gain."""
        photons=bool(photons)
        if not photons:
            self.monitorGainChoice=bool(gain)
        gain=bool(gain) or photons
        changed=(gain,photons)!=(self.monitorGain,self.monitorPhotons)
        self.monitorGain,self.monitorPhotons=gain,photons
        self.syncMonitorSources()
        if not changed:
            return
        self.updateBadges()
        what=('Monc Photons, per incident photon, N = (M - D t) q(E) S/(500 nA/V) (xray_fluxor route D)' if photons else
              'Monc with the gain correction, M x S/(5 uA/V), S from "#M Monc Gain"' if gain else
              'Monc counts M, no gain correction')
        if not getattr(self,'restoringSettings',False):   # #145: the restore lists every change in one message
            self.notify('Monitor normalisation: '+what
                    +'. Spectra, SPEC plots, the Pilatus frames and the line cut on show are recomputed (#433); GID and '
                    'frames at one Qz use it the next time they are computed. Ref Patch does not use it (it measures '
                    'the scale between scans).',title='Monitor',level='info')
        if self.selectedMcaScanNums is not None and len(self.selectedMcaScanNums)>0 and getattr(self,'mcaData',None):
            self.updateMcaPlotData()
        if self.det=='Pilatus' and len(self.ui.backgroundListWidget.selectedItems())>0:
            self.bgSelectionChanged()       # background and background-subtracted frames
        elif self.det=='Pilatus' and len(getattr(self,'selectedPilFramesNums',None) if getattr(self,'selectedPilFramesNums',None) is not None else ())>0:
            self.pilMonitorRedraw()         # #433: the frames on show, and their labels, by the new normalisation
        keep=self.ui.PlotWidget.currentWidget()
        self.updateSpecPlotData()
        self.ui.PlotWidget.setCurrentWidget(keep)   # #433: the menu works on any tab, and leaves it in front

    def pilMonitorRedraw(self):
        """#433 (the owner, 2026-12-03: "when normalization by monitor is changed ... the plot is correct and the
        axis labels autocorrect to match"): the Pilatus frames on show drawn again with the new monitor mode
        (their cache's key holds the gains, pilDisplayData), the colour bar's label with them; the line cut on show
        made again."""
        keep=self.ui.PlotWidget.currentWidget()
        try:
            self.updatePilPlotData()
        except Exception:
            self.log.exception('Pilatus frames after a change of monitor')
        self.ui.PlotWidget.setCurrentWidget(keep)
        if keep is self.ui.cutAreaTab and getattr(self,'cutData',None):
            try:
                self.updateCutData()
            except Exception:
                self.log.exception('line cut after a change of monitor')
            self.ui.PlotWidget.setCurrentWidget(keep)

    def monitorGainFactor(self,scannum,column,rate=None):
        """S_ref/S for scan ``scannum`` when the option is on and ``column``
        is Monc; 1 otherwise (and when the gain is unknown, said once).
        With "per photon" on, M/N per incident photon (F54); ``rate``: the
        monitor rate (Hz) for the dark term, else the scan's median
        Monc/Seconds."""
        if not self.monitorGain or str(column).lower()!='monc' or scannum is None:
            return 1.0
        spar=self.specPar.get(scannum,{})
        if self.monitorPhotons and spar.get('MoncGain') is not None:
            if rate is None:
                rate=scan_rate(self.specData.get(scannum,{}) if isinstance(self.specData,dict) else {})
            f,known=monitor_factor(spar,per_photon=True,rate_hz=rate)
            if not known:
                seen=getattr(self,'photonUnknownNoted',set())
                if (self.specFileName,scannum) not in seen:
                    seen.add((self.specFileName,scannum))
                    self.photonUnknownNoted=seen
                    wl=spar.get('Wavelength')
                    self.notify('Scan %d: photons per monitor count not known (%s); its values stay per monitor count.'
                                % (scannum,'energy %.3g keV outside 5-30 keV' % absorbers.energy_kev(wl)
                                   if isinstance(wl,(int,float)) and wl>0 else 'energy unknown'),
                                title='Monitor',level='warning')
                return 1.0
            return f
        if spar.get('MoncGain') is None:
            seen=getattr(self,'gainUnknownNoted',set())
            if not self.fileRecordsGain():
                # #292: the correction is on by default, and older files never recorded the gain: nothing to
                # correct and nothing to say on screen; the monitor badge's tooltip says it (rule 9)
                pass
            elif (self.specFileName,scannum) not in seen:
                seen.add((self.specFileName,scannum))
                self.gainUnknownNoted=seen
                self.notify('Scan %d: Monc gain unknown (%s); no gain factor applied to it.'
                            % (scannum,'"#M Monc Gain %s"' % spar['MoncGainText'] if 'MoncGainText' in spar else 'no #M above it'),
                            title='Monitor',level='warning')
            return 1.0
        return gain_factor(spar['MoncGain'])

    def fileRecordsGain(self):
        """True when some scan of the SPEC file on show has a Monc gain, or an unreadable "#M Monc Gain" line."""
        key=getattr(self,'specFileName',None)
        known=getattr(self,'gainRecordedCache',{})
        if key not in known:
            par=getattr(self,'specPar',{}) or {}
            known[key]=any(isinstance(v,dict) and (v.get('MoncGain') is not None or 'MoncGainText' in v)
                           for v in par.values())
            self.gainRecordedCache=known
        return known[key]

    def sumAllLegacy(self):
        """True when "Sum All" keeps the legacy mean of the normalised frames
        (the Reduction options page, F86; preference 'sum_all_legacy_average',
        off by default since 2026-11-23, F91)."""
        return bool(self.prefs.get('sum_all_legacy_average',False))

    def mcaLineOptions(self):
        """The MCA "Fit lines" options F90 P2 and P3 (preference
        'mca_line_options') (moved to lss_core.fitlines, #399)."""
        over=getattr(self,'mcaLineOverride',None)       # a workbook's preset restored: in memory, no preference
        if over:
            kept=dict(self.prefs.get('mca_line_options') or {})
            kept.pop('detector_width',None)
            kept.update(over)
            return fitlines.line_options({'mca_line_options':kept})
        return fitlines.line_options(self.prefs)

    def mcaFitPoisson(self):
        """True when "Fit lines" fits each spectrum by Poisson maximum
        likelihood (F90 P1) (moved to lss_core.fitlines, #399)."""
        return fitlines.poisson(self.prefs)

    def gisaxsRawCounts(self):
        """True when GISAXS keeps the raw counts it showed until 2026-11-23
        (preference 'gisaxs_raw_counts', for the Reduction options page, F86;
        off: GISAXS is per Monc like every other reduction)."""
        return bool(self.prefs.get('gisaxs_raw_counts',False))

    def pilFrameNormalised(self,i):
        """(value, error) of frame ``i`` per monitor (Monc), absorber and gain:
        what every reduction, the image display and GISAXS use (owner,
        2026-11-23: "all data is default normalized by monc, even gisaxs").
        Background-subtracted frames are normalised already (sumFiles);
        self.pilData keeps the frames as read, for the reductions that
        normalise them themselves (Ref Patch)."""
        if len(self.ui.backgroundListWidget.selectedItems())!=0:
            return self.pilData[i],self.pilErrorData[i]
        g=self.pilGains([self.pilScanNum[i]])
        return normalise.normalise_frame(self.pilData[i],self.pilErrorData[i],self.pilMonc[i],self.absfac,
                                         self.pil_AbsNum[i],model=self.errorModel,gain=1.0 if g is None else g[0])

    def pilSumNormalised(self,frames):
        """"Sum All" of the normalised frames: counts and monitors summed and
        normalised once, ΣN/ΣM (F91), or their mean ('sum_all_legacy_average').
        With "Reject outliers" (F40, #234) the pixels it finds are left out (lss_core.stack.masked_sum)."""
        d,e=zip(*[self.pilFrameNormalised(i) for i in frames])
        rej=self.pilStackRejection(frames)          # None with the legacy mean (and it says why)
        if self.sumAllLegacy():
            return cuts.mean_frame(list(d),list(e))
        norms=[self.pilNormaliser(i) for i in frames]
        if rej is not None:
            from lss_core import stack
            return stack.masked_sum(list(d),list(e),norms,rej.mask)
        return cuts.sum_frames(list(d),list(e),norms)

    def gisaxsData(self,frames):
        """(value, error) GISAXS is made from: per Monc, ΣN/ΣM when several
        frames are summed; with 'gisaxs_raw_counts' the raw counts, and their
        mean when summed, as until 2026-11-23."""
        if self.gisaxsRawCounts():
            if len(frames)==1:
                return self.pilData[frames[0]],self.pilErrorData[frames[0]]
            d,e=self.pilData[frames[0]],self.pilErrorData[frames[0]]**2
            for i in frames[1:]:
                d,e=d+self.pilData[i],e+self.pilErrorData[i]**2
            return d/float(len(frames)),np.sqrt(e)/float(len(frames))
        if len(frames)==1:
            return self.pilFrameNormalised(frames[0])
        return self.pilSumNormalised(frames)

    def initSumReject(self):
        """F40 (#234): "Reject outliers" beside "Sum All". The pixels of a frame that Poisson counting cannot explain
        from the other frames are left out of the sum (lss_core.stack). Off by default; enabled while Sum All is
        ticked."""
        from PyQt5.QtWidgets import QCheckBox
        box=QCheckBox('Reject outliers')
        box.setObjectName('pilRejectCheckBox')
        addendumtip.tip(box,'Leave out of the sum the pixels that Poisson counting cannot explain from the other frames.',
                        'main.reject-outliers')
        layout=self.ui.horizontalLayout_2
        layout.insertWidget(layout.indexOf(self.ui.gixSumCheckBox)+1,box)
        self.pilRejectCheckBox=box
        self.pilRejectCache=(None,None)
        box.setEnabled(False)
        self.ui.gixSumCheckBox.stateChanged.connect(lambda s: box.setEnabled(s!=0))
        box.stateChanged.connect(self.update2dPlots)

    def pilStackRejection(self,frames):
        """lss_core.stack.Rejection of the frames' raw counts (self.pilData, as read) when "Reject outliers"
        applies: Sum All, two or more frames, the ΣN/ΣM sum and no background subtraction; else None. The weights
        are the frames' pilNormaliser, as the sum's. Kept while the frames and their weights stay; each new result
        (or why none) is said once in the Messages pane."""
        box=getattr(self,'pilRejectCheckBox',None)
        if box is None or not box.isChecked() or self.ui.gixSumCheckBox.checkState()==0 or len(frames)<2:
            return None
        if self.sumAllLegacy():
            why='Sum All keeps the legacy mean (Reduction options); outliers are looked for only in the ΣN/ΣM sum'
        elif len(self.ui.backgroundListWidget.selectedItems())!=0:
            why='background-subtracted frames are no longer counts'
        else:
            why=None
        norms=tuple(float(self.pilNormaliser(i)) for i in frames)
        key=(tuple((i,id(self.pilData.get(i))) for i in frames),norms,why)
        if self.pilRejectCache[0]==key:
            return self.pilRejectCache[1]
        rej=None
        if why:
            self.notify('Reject outliers: not applied; %s.' % why,title='Sum All')
        else:
            from lss_core import stack
            try:
                rej=stack.find([self.pilData[i] for i in frames],norms)
            except ValueError as err:
                self.notify('Reject outliers: not applied (%s).' % err,title='Sum All')
            else:
                self.notify('Reject outliers: %s.' % rej.summary(),title='Sum All',level='info')
        self.pilRejectCache=(key,rej)
        return rej

    def pilNormaliser(self,i):
        """Frame ``i``'s weight in "Sum All": its monitor over the absorber and
        gain factors it is normalised with (lss_core.cuts.frame_normaliser)."""
        g=self.pilGains([self.pilScanNum[i]])
        return cuts.frame_normaliser(self.pilMonc[i],self.absfac,self.pil_AbsNum[i],1.0 if g is None else g[0])

    def pilPer(self):
        """#433: what the Pilatus values on show are divided by, for their labels: 'Monc', 'Monc, gain-corrected'
        (the gain correction on and the file records the gain) or 'incident photon' (Monc Photons)."""
        mode=self.monitorMode()
        if mode=='gain' and not self.fileRecordsGain():
            mode=False                     # nothing to correct: the values are per Monc
        return display.PER.get(mode,'Monc')

    def pilGains(self,scans):
        """Monitor-gain factors for Pilatus frames of ``scans`` (Pilatus
        frames are always normalised by Monc); None when the option is off,
        which keeps the legacy arithmetic."""
        if not self.monitorGain:
            return None
        return [self.monitorGainFactor(int(sc),'Monc') for sc in scans]

    def absFacChanged(self,text):
        try:
            value=float(text)
        except ValueError:
            return          # partly typed; the last valid value stays in use
        if value>0:
            self.absfac=value

    def noteMcaAbsorbers(self):
        """Say where the absorber setting of the listed MCA scans came from:
        getandsave_mca writes no #A, so it is the last #A above the scan
        (owner, 2026-11-17, F50), or unknown when there is none."""
        seen=getattr(self,'mcaAbsorberNoted',set())
        inferred,unknown={},[]
        for i in self.selectedScanNums:
            spar=self.specPar.get(i,{})
            if (self.specFileName,i) in seen or spar.get('Detector')!='Vortex':
                continue
            seen.add((self.specFileName,i))
            if spar.get('Absorber') is None:
                unknown.append(i)
            elif 'AbsorberFrom' in spar:
                inferred.setdefault((spar['Absorber'],spar['AbsorberFrom']),[]).append(i)
        self.mcaAbsorberNoted=seen
        if inferred:
            self.notify('MCA scans record no absorber setting; it is taken from the last #A above each scan '
                        '(absorbers do not change during a scan), and normalised spectra are multiplied by '
                        '%s: ' % self.absorberText()
                        +'; '.join('scan(s) %s: n = %g from the #A of scan %d' % (listText(v),k[0],k[1])
                                   for k,v in sorted(inferred.items(),key=lambda kv:kv[1][0]))+'.',
                        title='Absorbers',level='info')
        if unknown:
            self.notify('MCA scan(s) %s: no #A above them in the file, so the absorber setting is unknown; '
                        'no absorber factor is applied.' % listText(unknown),title='Absorbers',level='info')

    def mcaAbsorberFactor(self,i):
        """absfac**n for MCA spectrum ``i`` (1 when its setting is unknown)."""
        return fluorescence.absorber_factor(self.absfac,getattr(self,'mcaAbsorber',{}).get(i))

    def mcaSelectedScanChanged(self):
        self.ui.statusBar.clearMessage()
        self.selectedMcaScans=self.ui.imageListWidget.selectedItems()
        self.selectedMcaScanNums=[self.ui.imageListWidget.row(items) for items in self.selectedMcaScans]
        self.mcafitplotstatus=0
        self.mcaFitCurves=None          # Fit lines' curves belong to the spectra they were fitted on
        self.mcaLiveDropLeft()          # #743 (e): a stopped display whose spectra left the selection is dropped now
        try:
            self.ui.PlotWidget.setCurrentWidget(self.ui.mcaTab)
            self.updateMcaPlotData()
        except:
            self.ui.statusBar.showMessage('Warning:: Some scans maybe missing!')
            
            
            
    def updateMcaPlotData(self):
        if len(self.selectedMcaScanNums)==0:
            pass
        elif (self.mcaMonitor()!='None' and
              any(i in self.mcaData and self.mcaMonitor() not in self.mcaData[i]
                  for i in self.selectedMcaScanNums)):
            self.messageBox('The monitor '+self.mcaMonitor()+' is not in the MCA data, please choose another one.')
        else:

            self.ui.statusBar.clearMessage()
            self.mcaDrawn=[]                # #475: the spectra mcaPlot collects, drawn by mcaPlotSettings
            self.nomMcaData={}
            self.mcaKeVData={}          # the same spectra in the core's keV, for the sums, fits and recipes
            self.mcaPlotFactors={}      # each spectrum's Offset factor, for its fits (mcaFitCurvesDrawn)
            fact=1.0
            # No loading window or progress here (owner, 2026-12-08: the status bar's "Reading MCA spectra" froze
            # at 9 %): the files were read when the scans were selected (updateMcaImageList), and this loop only
            # normalises and collects, about 40 ms for 150 spectra. Its modal window handled events at every
            # step, so a click could start other work (Fit lines) inside the loop, and the loop's progress stayed
            # in the status bar, unfinished, until that work ended.
            self.mcaMax=0
            self.absfac=self.absorberModel()
            self.mcaAbsfacUsed=self.absfac
            self.mcaGainUsed=self.monitorMode() if self.mcaMonitor()=='Monc' else False
            if self.mcaMonitor()!='None':
                self.noteMixedAbsorbers([self.mcaAbsorber[i] for i in self.selectedMcaScanNums
                                         if getattr(self,'mcaAbsorber',{}).get(i) is not None],'The selected MCA spectra')

            for i in self.selectedMcaScanNums:
                y=pl.array(self.mcaData[i]['Vortex'],dtype='float')
                if self.ui.mcaCalibCheckBox.checkState()!=0:
                    self.ui.mcaCalibConLineEdit.setText(str(self.mcaPar[i]['Calib'][0]))
                    self.ui.mcaCalibLinLineEdit.setText(str(self.mcaPar[i]['Calib'][1]))
                    self.ui.mcaCalibQuaLineEdit.setText(str(self.mcaPar[i]['Calib'][2]))
                con=float(self.ui.mcaCalibConLineEdit.text())
                lin=float(self.ui.mcaCalibLinLineEdit.text())
                qua=float(self.ui.mcaCalibQuaLineEdit.text())
                if self.mcaMonitor()!='None':
                    monitor=self.mcaMonitor()
                    n=self.mcaData[i][monitor]
                    tc=self.mcaPar[i]['Time'][1]/self.mcaPar[i]['Time'][2]  #real count time correction
                    a=self.mcaAbsorberFactor(i)
                    try:
                        r=float(n)/float(self.mcaPar[i]['Time'][1])     # this spectrum's monitor rate
                    except (KeyError,IndexError,TypeError,ValueError,ZeroDivisionError):
                        r=None
                    g=self.monitorGainFactor(self.mcaScanOf.get(i),monitor,rate=r)
                    self.nomMcaData[i]=fluorescence.normalise_spectrum(self.mcaData[i]['Vortex'],self.mcaPar[i],n,(con,lin,qua),self.errorModel,a,g)
                    a=a*g      # both factors on the plotted spectrum
                else:
                    n=1
                    tc=1
                    a=1.0       # raw counts: no absorber factor
                    self.nomMcaData[i]=fluorescence.normalise_spectrum(self.mcaData[i]['Vortex'],self.mcaPar[i],None,(con,lin,qua))
                self.mcaScale=self.mcaEnergyScale((con,lin,qua))
                self.mcaKeVData[i]=np.array(self.nomMcaData[i],float)
                self.nomMcaData[i][:,0]*=self.mcaScale      # the tab works in eV (owner, 2026-12-01); the core in keV
                x=self.nomMcaData[i][:,0]
                self.mcaLabel=str(i+1)+' Qz='+'%.4f'%self.mcaPar[i]['Q'][2]
                if self.ui.mcaOffsetCheckBox.checkState()!=0:
                    fact=fact*float(self.ui.mcaOffsetLineEdit.text())
                self.mcaPlotFactors[i]=fact
                self.mcaPlot(x,y,n,tc,fact,a)
            self.mcaPlotSettings(view='home')     # a new drawing: every point, or Plot options' fixed ranges
            self.ui.statusBar.showMessage('Done')
        self.mcaPreviewsData()          # #738 Task 7a: the Fit setup previews follow the spectra on show
        
    def mcaMonitor(self):
        """The MCA monitor column: Monc for Monc Photons (its factor is the per-photon one, #292)."""
        text=str(self.ui.mcaNormComboBox.currentText())
        return 'Monc' if text==self.MONC_PHOTONS else text

    def mcaPlot(self,x,y,n,tc,fact,a=1.0):
        if self.mcaMonitor()!='None' and self.errorModel.budget:
            u=self.errorModel.monitor.relative(n)
            yerr=pl.sqrt(y/n**2*tc**2+(y/n*tc)**2*u**2)
        elif self.mcaMonitor()!='None':
            yerr=pl.sqrt(y+y**2/n)/n*tc
        else:
            yerr=pl.sqrt(y)
        y=y/n*tc
        if a!=1.0:      # absorber factor absfac**n
            y,yerr=y*a,yerr*a
        self.mcaMax=max(self.mcaMax,max(y+yerr))
        # #475: collected here, drawn by mcaPlotSettings on the spectra panel (one data path and one bar path each)
        self.mcaDrawn.append(dict(x=np.array(x,dtype=float),y=fact*np.asarray(y,dtype=float),
                                  e=fact*np.asarray(yerr,dtype=float)*np.ones(len(y)),label=self.mcaLabel))

        
    def updateMCAPlotVline(self):
        """Return in the Range field: the spectra drawn again with the range lines, every point in view (as before)."""
        self.mcaPlotSettings()

    def mcaPlotSettings(self,*_a,view='all'):
        """Draw the spectra ``mcaPlot`` collected on the spectra panel (#475, views.spectra) with the tab's choices: log
        x and y (only when something is positive to show, as before), grid, legend and its place, the range lines from
        the Range field, Fit lines' curves, the older Fit Peak dialog's fit and its residuals (F74), the line markers
        (#170). ``view``: 'all' (every point drawn: matplotlib's autoscale(tight=True) of before), 'home' (that, or the
        fixed ranges of Plot options: a new drawing), 'keep' (the view the user is looking at, while the log scales
        stay) or ((x0, x1), (y0, y1)). The box signals call it with their state, which is ignored."""
        u=self.ui
        self.mcaLogX=u.mcaLogXCheckBox.checkState()
        self.mcaLogY=u.mcaLogYCheckBox.checkState()
        self.mcaGrid=u.mcaGridCheckBox.checkState()
        spectra=list(getattr(self,'mcaDrawn',None) or [])
        try:
            left,right=(float(v) for v in str(u.mcaRanLineEdit.text()).split(':'))
            ranges=(left,right,float(getattr(self,'mcaMax',0.0) or 0.0))
        except ValueError:
            ranges=None
        fits=self.mcaFitCurvesDrawn()        # Fit lines' curves, at every redraw
        spectra,more=self.mcaElementsOverlay(spectra)     # #570: the picked point's seven elements (Elements on)
        fits=fits+more
        title='Fluorescence Spectrum'+(' (per-element fits: %s)' % self.mcaElementsMethodText()
                                       if more and self.mcaElementsMethodText() else '')
        fitted=self.mcafitplotstatus==1
        if fitted:                           # the older Fit Peak dialog's fit: red, under the spectra (zorder 1)
            fit=np.array(self.peakfitdata)
            label=self.peakFitLabel()        # 'fit, χ²/dof ...' while the residuals are shown, else no legend entry
            fits.append(dict(x=fit[:,0],y=fit[:,1],colour='r',style='-',width=1.5,name=label or '',
                             legend=bool(label),z=1.0))
        item=getattr(self,'peakFitResiduals',None) if fitted else None
        res=dict(x=item[0],r=item[1]) if (item is not None and self.fitResidualsShown()) else None   # F74
        positive=lambda key: any(np.any(np.asarray(s[key],float)>0) or (key=='y' and np.any(s['y']+s['e']>0))
                                 for s in spectra)
        self.mcaSpectra.show_plot(dict(
            spectra=spectra,fits=fits,ranges=ranges,residuals=res,
            logx=self.mcaLogX!=0 and positive('x'),logy=self.mcaLogY!=0 and positive('y'),
            grid=self.mcaGrid!=0,legend=u.mcaLegendCheckBox.checkState()!=0,
            legend_loc=u.mcaLegendLocComboBox.currentIndex()+1,title=title,
            xlabel='Energy (eV)' if self.mcaTabScale()!=1.0 else 'Channel',ylabel='Intensity'),view=view)
        self.drawMcaLineMarkers()       # #170: markers never change the view
        if getattr(self,'mcaCheckPages',None):
            self.mcaCheckChanged()      # #354: the sub-tabs follow the spectra
            
    def saveMcaData(self):
        unread=[i for i in self.selectedMcaScanNums if i not in getattr(self,'nomMcaData',{})]
        if unread:          # a selection refused (its monitor is not in the MCA data) is kept but not read
            self.messageBox('Not exported: %d of the selected spectra are not read; choose a monitor that the MCA '
                            'data has.' % len(unread))
            return
        self.saveMcaFileName=QFileDialog.getSaveFileName(caption='Export MCA spectra (the name gets <frame>_<Qz>_mca.txt)',
                                                         directory=self.directory)[0]
        if self.saveMcaFileName=='':   # dialog cancelled: write nothing
            return
        self.saveMcaFileName=self.exportStem(self.saveMcaFileName,('_mca.txt',))
        names=[(self.saveMcaFileName+'_'.join(itemLabels(self.ui.imageListWidget.item(i)))+'_''%.4f'%self.mcaPar[i]['Q'][2]
                +'_mca.txt',i) for i in self.selectedMcaScanNums]
        existed=self.existingFiles([n for n,_ in names])
        for self.fmcaName,i in names:
            np.savetxt(self.fmcaName,self.nomMcaData[i],fmt='%.4f\t%.4e\t%.4e')
        self.exportNotice([n for n,_ in names],existed)
            
    def mcaPeakFit(self):  #fit the mca spectrum
        self.mcafitstatus=1 #let self.peakfit know it's mca fit
        self.mcafitallstatus=0
        self.mcaFitCurves=None          # the legacy fit's curve replaces Fit lines'
        self.peakFit()
        
    def mcaPeakFitAll(self): #fit all selected spectrum
        self.mcafitallstatus=1
        self.mcaFitCurves=None
        self.peakFit()
 
    # def mcaSum(self):  # sum one selected spectrum with given range
    #     data=self.nomMcaData[self.selectedMcaScanNums[0]]
    #     ini=max(float(str(self.ui.mcaRanLineEdit.text()).split(':')[0]),data[0][0])
    #     fin=min(float(str(self.ui.mcaRanLineEdit.text()).split(':')[1]),data[-1][0])
    #     print ini, fin
    #     dataran=np.where((np.logical_and(data[0:]<=fin,data[0:]>=ini)))
    #     print dataran[0]
    #     newdata=data[dataran[0][0]:dataran[0][-1]+1]
    #     print newdata
    #     print np.sum(newdata[:,1]), np.sqrt(np.sum(newdata[:,2]**2))
    
    def mcaSumAll(self):  #sum all selected spectrum with given range
        try:
            gain=self.monitorMode() if self.mcaMonitor()=='Monc' else False
            if self.selectedMcaScanNums is not None and len(self.selectedMcaScanNums)>0 and (
                    self.absorberModel()!=getattr(self,'mcaAbsfacUsed',None)
                    or gain!=getattr(self,'mcaGainUsed',False)):
                self.updateMcaPlotData()        # the absorber factor or the gain option changed since
        except ValueError:
            pass
        self.mcaIntData=[]
        self.mcaLiveRowsAnew()          # #743: a Fit lines stopped after this gives way to these rows (B1)
        self.noteMcaIntOrigin()
        self.forgetMcaElements()
        self.ui.mcaDataListWidget.clear(); self.restoreMcaListToolTip()     # window sums: no fit chosen
        if getattr(self,'mcaFitCurves',None):
            self.mcaFitCurves=None      # window sums: Fit lines' curves no longer go with the list
            self.redrawMcaKeepingView()
        gone=self.mcaDoubtApply('Sum All')      # #621: the spectra the monitor rule leaves out
        try:
            for i in range(len(self.selectedMcaScanNums)):
                if self.selectedMcaScanNums[i] in gone:
                    continue
                data=self.mcaKeV(self.selectedMcaScanNums[i])     # the core's keV: the sum the script makes
                k=self.mcaTabScale()
                u=None
                mon=self.mcaMonitor()
                if self.errorModel.budget and mon!='None':
                    u=float(self.errorModel.monitor.relative(self.mcaData[self.selectedMcaScanNums[i]][mon]))
                inten,error,ini,fin=fluorescence.window_sum(data,float(str(self.ui.mcaRanLineEdit.text()).split(':')[0])/k,float(str(self.ui.mcaRanLineEdit.text()).split(':')[1])/k,u)
                frame=self.selectedMcaScanNums[i]+1
                qz=self.mcaPar[self.selectedMcaScanNums[i]]['Q'][2]
                try:
                    energy=self.mcaPar[self.selectedMcaScanNums[i]]['Energy']
                except:
                    energy=10.0
                #print newdata, inten, error
                self.mcaIntData.append([frame, qz, energy, inten, error])
                if self.ui.mcaXAxisComboBox.currentIndex()==0:
                    string=str(int(frame))+'\t'+'%.4e'%inten+'\t'+'%.4e'%error
                elif self.ui.mcaXAxisComboBox.currentIndex()==1:
                    string='%.4f'%qz+'\t'+'%.4e'%inten+'\t'+'%.4e'%error
                else:
                    string='%.4f'%energy+'\t'+'%.4e'%inten+'\t'+'%.4e'%error
                self.ui.mcaDataListWidget.addItem(string)
            self.updateMcaIntPlot()
            self.keepMcaRange()
            rng=str(self.ui.mcaRanLineEdit.text()).split(':')
            k=self.mcaTabScale()               # the recipe's window in the core's keV
            self.mcaSumScript=(sorted(int(n) for n in self.selectedScanNums),float(rng[0])/k,float(rng[1])/k,
                               len(self.selectedMcaScanNums)==self.ui.imageListWidget.count())
            self.mcaDoubtUsed=self.mcaDoubtJudged     # #621: the rule these rows were made with, for the recipe
            self.mcaLinesFit=None   # window sums, not Fit lines (#145)
            self.mcaMerges=[]       # Merge actions since this Sum All, for the Script pane
            self.command='Flu Sum, scans=['+listText(np.sort(self.selectedScanNums))+'], energy range=['+str(ini)+':'+str(fin)+']'
        except:
            self.messageBox('Please input the proper sum range in the format of "min:max"!')
            self.ui.mcaRanLineEdit.setText(self.mcaRangeKept())
            return
    
    def mcaAcceptPeak(self,num=0): #accecpt the fitting result, save the data, and update the mca integral plot 
        self.mcaSumScript=None   # the intensities no longer come from one Sum All
        if num>=len(self.selectedMcaScanNums) or not hasattr(self,'fitpeakpara') or not hasattr(self,'fiterror'):
            self.messageBox('Please select an MCA frame and fit its peak first!')
            return
        frame=self.selectedMcaScanNums[num]+1
        qz=self.mcaPar[self.selectedMcaScanNums[num]]['Q'][2]
        try:
            energy=self.mcaPar[self.selectedMcaScanNums[num]]['Energy']
        except:
            energy=10
       # print self.fitpeakpara
        k=self.mcaTabScale()          # height x width with the width in keV, as before the tab went to eV
        inten=self.fitpeakpara[0][1]*self.fitpeakpara[0][2]/k
        error=np.sqrt(self.fitpeakpara[0][1]**2*self.fiterror[2]**2+self.fitpeakpara[0][2]**2*self.fiterror[1]**2)/k
       # print frame, qc, energy, inten, error
        rows=[list(r) for r in self.mcaIntData]     # a Merge leaves an array (release push, 2026-11-26)
        row=[frame, qz, energy, inten, error]
        if rows and len(rows[0])>=7:                # Fit lines' rows (F110): no reader's fit for this point
            row+=[float('nan'),float('nan')]
        rows.append(row)
        self.mcaIntData=rows
        self.noteMcaIntOrigin()
        self.forgetMcaElements()
        if self.ui.mcaXAxisComboBox.currentIndex()==0:
            string=str(int(frame))+'\t'+'%.4e'%inten+'\t'+'%.4e'%error 
        elif self.ui.mcaXAxisComboBox.currentIndex()==1:
            string='%.4f'%qz+'\t'+'%.4e'%inten+'\t'+'%.4e'%error
        else:
            string='%.4f'%energy+'\t'+'%.4e'%inten+'\t'+'%.4e'%error
        self.ui.mcaDataListWidget.addItem(string)
        self.updateMcaIntPlot()
        
    def updateMcaIntPlot(self,keep_fixed=False,check=True):
        """The MCA integrals (the lower pane). Autoscaled to show every point drawn (the owner, 2026-12-01: "autoscale
        the lower pane to show all the new reduced data"): a fixed range of Plot options (This plot) applies only when
        ``keep_fixed``, the redraw that follows a change of the plot options. ``check`` False (#743: the live
        drawing of the elements' stage dropped, mcaLiveClear): the rows are unchanged, so the Fit check is not redrawn,
        and its play goes on."""
        show=self.mcaLiveShown()
        if show is not None and show.owns_pane():       # #743: Fit lines' sum, running or stopped: its live rows
            self.mcaLivePaneDraw(show,full=True,draw=False,keep_fixed=keep_fixed)
            self.ui.mcaIntPlotMplWidget.canvas.draw()
            if check and getattr(self,'mcaCheckPages',None):
                self.mcaCheckChanged()      # #354: the result panel follows the integrals
            return
        import mplwidget
        self.ui.mcaIntPlotMplWidget.canvas.ax.clear()
        if not keep_fixed:
            mplwidget.skip_fixed_ranges(self.ui.mcaIntPlotMplWidget.canvas.ax)
        self.ui.mcaIntPlotMplWidget.canvas.ax.set_ylabel('Integral Intensity')
        try:
            data=np.array(self.mcaIntData)
            y=data[:,3]
            yerr=data[:,4]
            if self.ui.mcaXAxisComboBox.currentIndex()==0:
                x=data[:,0]
                self.ui.mcaIntPlotMplWidget.canvas.ax.set_xlabel('Frame')
            elif self.ui.mcaXAxisComboBox.currentIndex()==1:
                x=data[:,1]
                self.ui.mcaIntPlotMplWidget.canvas.ax.set_xlabel(r'$Q_z$'+' '+r'$[\AA^{-1}]$')
            else:
                x=data[:,2]
                self.ui.mcaIntPlotMplWidget.canvas.ax.set_xlabel('Energy (keV)')
            two=data.shape[1]>=7                    # F110: the reader's fit (default) and XeRay beside it
            iax=self.ui.mcaIntPlotMplWidget.canvas.ax
            sumon=not self.mcaElementsViewOn() or self.mcaElementsView['show_sum']      # #570: the Sum switch
            if sumon:
                V.points(iax,x,y,yerr,k=len(iax.containers),label='#0 reader\'s fit' if two else '#0',fmt='o')
            if two and sumon:
                V.points(iax,x,data[:,5],data[:,6],k=len(iax.containers),label='#0 XeRay',fmt='s',mfc='none')
            pm=self.mcaPymcaAligned()
            if sumon and pm is not None and len(pm)==len(x):       # the PyMca option (owner, 2026-11-29)
                k=[i for i,v in enumerate(pm) if v is not None]
                if k:
                    V.points(iax,np.asarray(x)[k],[pm[i][0] for i in k],[pm[i][1] for i in k],k=len(iax.containers),
                             label='#0 PyMca (SNIP 0.15 keV)',fmt='^',mfc='none')
        except:
            self.messageBox('no mca integral data to process.')
        try:
            self.drawMcaElementsInt(self.ui.mcaIntPlotMplWidget.canvas.ax)     # #570: combined, elements, ratio
        except Exception:
            self.log.exception('the per-element curves could not be drawn')
            self.notify('The per-element curves could not be drawn (see the log).',title='Plot')
        if len(self.selectedmcafiles_rows)!=0: #plot the loaded mca int data
            for i in range(len(self.selectedmcafiles_rows)):
                data1=np.loadtxt(str(self.mcafiles[self.selectedmcafiles_rows[i]]),comments='#')
                iax=self.ui.mcaIntPlotMplWidget.canvas.ax
                V.points(iax,data1[:,0],data1[:,1],data1[:,2],k=len(iax.containers),label='#'+str(self.selectedmcafiles_rows[i]+1),fmt='o')
        if show is not None and not show.owns_pane() and show.has_elements():
            self.mcaLivePaneDraw(show,full=True,draw=False)     # #743: the elements' points so far, over the sum
        leg=V.legend(self.ui.mcaIntPlotMplWidget.canvas.ax,loc=2)
        if self.mcaElementsMethodText() and self.mcaElementsPaired() is not None and any(
                l.startswith('combined') or l.startswith('element') for l in
                [c.get_label() for c in self.ui.mcaIntPlotMplWidget.canvas.ax.containers]):
            leg.set_title('per-element method: %s' % self.mcaElementsMethodText())      # the fit code's, named
        self.ui.mcaIntPlotMplWidget.canvas.draw()
        if check and getattr(self,'mcaCheckPages',None):
            self.mcaCheckChanged()      # #354: the result panel follows the integrals

    def mcaLimitOf(self,i):
        """Row ``i``'s 95 % interval where Fit lines gave no number (#366), in the list's units (area per channel
        width, as _flu.txt), or None: dict(upper, area, error, lower, limit)."""
        lims=getattr(self,'mcaLineLimits',None)
        if not lims or getattr(self,'mcaLimitsRows',None) is not self.mcaIntData or i>=len(lims[0]):
            return None
        if np.isfinite(self.mcaIntData[i][3]):
            return None
        v,step=lims[0][i],lims[1]
        return dict(upper=v['upper']/step,area=v['area']/step,error=v['error']/step,lower=v['lower']/step,
                    limit=bool(v['limit']))

    def mcaWidthErrOf(self,i):
        """Row ``i``'s dI_width after Fit lines (#420: the area's error from the uncertainty of the sum's width,
        common to the series), in the list's units (as dI), or None: the width not fitted on the sum (the
        fallback, the detector's width, a fixed width), or the rows changed since (a merge, a row deleted)."""
        we=getattr(self,'mcaLineWidthErr',None)
        if not we or getattr(self,'mcaLimitsRows',None) is not self.mcaIntData or i>=len(we[0]):
            return None
        return we[0][i]/we[1]

    MCA_WIDTH_TIP=('dI_width (#420): the error of this area from the uncertainty of the line\'s width, fitted on the '
                   'series\' sum: half the change of the area between refits at the width plus and minus its error '
                   '(the step capped at 0.25 x the width). It is common to every spectrum of the series, so it is kept '
                   'apart from dI (owner, 2026-12-04: "Keep the error terms separate as this is more controlled"): it '
                   'cancels in ratios and trends within the series; for a single number, or a comparison with '
                   'another series, add it to dI in quadrature. Export writes it to <name>_flu_width.txt (x, I, dI, '
                   'dI_width), as scripting\'s save does. Not shown after a Merge or a deleted row (it belongs to the '
                   'rows Fit lines made). docs/notes/2026-12-04-width-error-column.md.')

    def mcaFallbackOf(self,i):
        """Row ``i``'s Fit lines fallback (#407: the sum's line not used, the line fitted at the detector's width),
        or None: dict(why, lim), ``lim`` its 95 % interval as mcaLimitOf gives it (None when not kept)."""
        why=getattr(self,'mcaLineFallback','')
        if not why or getattr(self,'mcaLimitsRows',None) is not self.mcaIntData or i>=len(self.mcaIntData):
            return None
        lims=getattr(self,'mcaLineLimits',None)
        lim=None
        if lims and i<len(lims[0]):
            v,step=lims[0][i],lims[1]
            lim=dict(upper=v['upper']/step,area=v['area']/step,error=v['error']/step,lower=v['lower']/step,
                     limit=bool(v['limit']))
        return dict(why=why,lim=lim)

    @staticmethod
    def mcaFallbackTip(fb):
        lim=fb['lim']
        return ('Fit lines\' fallback (#407): the sum\'s line failed its check (#259), so this number is flagged: '
                'the line at the detector\'s width, its error conditional on that width, or with the Fallback off '
                'the unchecked fit. Why and how: %s.%s The '
                'fallback\'s pulls on the public blanks: SD about 1 (docs/notes/'
                '2026-12-03-fit-lines-box-window-and-fallback.md). Export writes these rows to _flu.txt with '
                '"fallback" in its header, and the intervals to _flu_limits.txt.'
                % (fb['why'],' Its 95 %% Feldman-Cousins interval: %s.' % (
                    '< %.3g (upper limit)' % lim['upper'] if lim['limit'] else '[%.3g, %.3g]' % (lim['lower'],lim['upper']))
                   if lim else ''))

    @staticmethod
    def mcaLimitText(lim):
        if lim['limit']:
            return '< %.2e\t(95 %% upper limit)' % lim['upper']
        return '[%.2e, %.2e]\t(95 %% interval)' % (lim['lower'],lim['upper'])

    @staticmethod
    def mcaLimitTip(lim):
        return ('No number here (since #739 step 9b only where the input is missing). Instead, the 95 %% '
                'Feldman-Cousins interval of the line\'s area at the detector\'s '
                'width and the line\'s energy (#261): [%.3g, %.3g], from the area %.3g +- %.3g. %s Measured coverage on '
                'the public blanks 0.83-0.96 per line (Gaussian-approximation intervals; '
                'docs/notes/2026-12-02-escape-fit-and-limits.md). Export writes them to <name>_flu_limits.txt, not to '
                '_flu.txt.' % (lim['lower'],lim['upper'],lim['area'],lim['error'],
                               'The interval reaches zero: quote the upper end only.' if lim['limit'] else ''))

    def updateMcaInt(self):
        if not len(getattr(self,'mcaIntData',None) or []):      # no rows yet: X-axis changed before Sum All or Fit lines
            self.ui.mcaDataListWidget.clear()
            return
        try:
            self.ui.mcaDataListWidget.clear()
            paired=self.mcaElementsPaired() if self.mcaElementsViewOn() else None    # once, not once a row (#743)
            for i in range(len(self.mcaIntData)):
                if self.ui.mcaXAxisComboBox.currentIndex()==0:
                    string=str(self.mcaIntData[i][0])+'\t'+'%.4e'%self.mcaIntData[i][3]+'\t'+'%.4e'%self.mcaIntData[i][4] 
                elif self.ui.mcaXAxisComboBox.currentIndex()==1:
                    string='%.4f'%self.mcaIntData[i][1]+'\t'+'%.4e'%self.mcaIntData[i][3]+'\t'+'%.4e'%self.mcaIntData[i][4]
                else:
                    string='%.4f'%self.mcaIntData[i][2]+'\t'+'%.4e'%self.mcaIntData[i][3]+'\t'+'%.4e'%self.mcaIntData[i][4]
                lim=self.mcaLimitOf(i)
                if lim is not None:            # #366: no number; the 95 % interval, flagged, never as a value
                    head=string.split('\t')[0]
                    string=head+'\t'+self.mcaLimitText(lim)
                wid=self.mcaWidthErrOf(i) if lim is None else None
                if wid is not None:            # #420: its own column beside dI, never folded into it
                    string+='\tdI_width %.4e' % wid
                if len(self.mcaIntData[i])>=7:     # F110: XeRay beside the reader's fit
                    string+='\tXeRay %.4e\t%.4e' % (self.mcaIntData[i][5],self.mcaIntData[i][6])
                pm=self.mcaPymcaAligned()
                if pm is not None and pm[i] is not None:     # the PyMca option (owner, 2026-11-29)
                    string+='\tPyMca %.4e\t%.4e' % pm[i]
                self.ui.mcaDataListWidget.addItem(string)
                fb=self.mcaFallbackOf(i) if lim is None else None
                it=self.ui.mcaDataListWidget.item(self.ui.mcaDataListWidget.count()-1)
                tip=''
                if lim is not None or fb is not None:
                    it.setForeground(QColor('#a05a00'))
                    tip=self.mcaLimitTip(lim) if lim is not None else self.mcaFallbackTip(fb)
                elif wid is not None:
                    tip=self.MCA_WIDTH_TIP
                etip=self.mcaElementsTip(i,paired)        # #570: the fit code's words per element at this point
                if etip:
                    tip=tip+'\n\n'+etip if tip else etip
                if tip:
                    it.setToolTip(tip)
            self.updateMcaIntPlot()
        except:
            self.messageBox('no mca integral data to process.')
                
    def mcaIntMergeDia(self):
        Dialog=QDialog(self)
        self.uimcamerge=uic.loadUi(resource('mcamerge.ui'), Dialog)
        self.uimcamerge.label.setText('Merge window')
        x=['frame','qz','energy'][self.ui.mcaXAxisComboBox.currentIndex()]
        rows=getattr(self,'mcaIntData',None)
        frac=self.mcaPresetChecks()[1]        # #738: the preset's Merge window (Checks and output), 0.1 by default
        default=self.mcaMergeWindowDefault(rows,x,frac)
        self.uimcamerge.resLineEdit.setText('%.6g' % default)
        step=None
        if x=='qz' and default and frac:
            step=default/frac
        elif x=='qz' and rows is not None and len(rows):     # a share of 0: the step, known, said all the same
            step=fluorescence.grid_step([r[1] for r in rows]) or None
        addendumtip.tip(self.uimcamerge.resLineEdit,
            'Points closer than this on the x axis are merged; on the Qz axis the default is %g x the Qz grid step '
            '(%s).' % (frac,'%.4g 1/A' % step if step else 'not known'),'mca.merge-window')
        self.uimcamerge.show()
        self.uimcamerge.cancelPushButton.clicked.connect(self.mcaMergeDiaClose)
        self.uimcamerge.okPushButton.clicked.connect(self.mcaIntMerge)
            
    def mcaMergeDiaClose(self):
        self.uimcamerge.close()
        
    
    def mcaIntMerge(self):
        try:
            resolution=float(self.uimcamerge.resLineEdit.text())
            x=['frame','qz','energy'][self.ui.mcaXAxisComboBox.currentIndex()]
            self.mcaIntData=fluorescence.merge_rows(self.mcaIntData,x,resolution)
            self.mcaLiveRowsAnew()      # #743: a Fit lines stopped after this gives way to these rows (B1)
            self.forgetMcaElements()
            if getattr(self,'mcaSumScript',None):
                self.mcaMerges=getattr(self,'mcaMerges',[])+[(resolution,x)]
            self.uimcamerge.close()
            self.updateMcaInt()
        except Exception:
            self.messageBox('no mca integral data to process.')

    def mcaDelIntData(self):
        self.mcaSumScript=None   # the intensities no longer come from one Sum All
        items=self.ui.mcaDataListWidget.selectedItems()
        self.mcaIntData=list(self.mcaIntData)
        if items:
            self.forgetMcaElements()
        for item in items:
            self.mcaIntData.pop(self.ui.mcaDataListWidget.row(item))
            self.ui.mcaDataListWidget.takeItem(self.ui.mcaDataListWidget.row(item))
        self.updateMcaIntPlot()
        
    def mcaSaveIntData(self):
        try:
            caption=('Export fluorescence integrals (the name gets _flu.txt; after Fit lines also _flu_xeray.txt, '
                     '_flu_limits.txt and _flu_width.txt')
            if self.prefs.get('mca_elements',False):      # #570: the per-element results beside, after Fit lines
                caption+=', and with the per-element fits _flu_combined.txt and _flu_elements.txt'
            self.saveFileName=QFileDialog.getSaveFileName(caption=caption+')',directory=self.directory)[0]
            if self.saveFileName=='':   # dialog cancelled: write nothing
                return
            self.saveFileName=self.exportStem(self.saveFileName,('_flu_xeray.txt','_flu_combined.txt','_flu_elements.txt','_flu.txt'))
            files=[self.saveFileName+'_flu.txt',self.saveFileName+'_flu_xeray.txt']
            if self.prefs.get('mca_elements',False) and self.mcaElementsPaired() is not None:
                files+=[self.saveFileName+'_flu_combined.txt',self.saveFileName+'_flu_elements.txt']
            existed=self.existingFiles(files)
            fid=open(self.saveFileName+'_flu.txt','w')
            try:
                fid.write('#'+str(self.command)+'\n')
            except:
                pass
            used=(getattr(self,'mcaLinesFit',None) or {}).get('preset')      # #636: the preset the fit was made under
            if used:
                fid.write('#preset: '+mcapresets.to_json(used)+'\n')
            main=self.mcaMainLine()                          # #739 step 9: which result these rows are
            if main:
                fid.write('#'+main+'\n')
            for i in range(len(self.mcaIntData)):
                if self.ui.mcaXAxisComboBox.currentIndex()==0:
                    fid.write(str(self.mcaIntData[i][0])+'\t'+str(self.mcaIntData[i][3])+'\t'+str(self.mcaIntData[i][4])+'\n')
                elif self.ui.mcaXAxisComboBox.currentIndex()==1:
                    fid.write(str(self.mcaIntData[i][1])+'\t'+str(self.mcaIntData[i][3])+'\t'+str(self.mcaIntData[i][4])+'\n')
                else:
                    fid.write(str(self.mcaIntData[i][2])+'\t'+str(self.mcaIntData[i][3])+'\t'+str(self.mcaIntData[i][4])+'\n')
            fid.close()
            self.mcaExportElements(self.saveFileName)        # #570: only after Fit lines with the preference on
            files+=self.mcaExportSumBeside(self.saveFileName)    # Combined the main result: the sum's set too
            if getattr(self,'mcaLineLimits',None) and any(
                    self.mcaLimitOf(i) is not None or self.mcaFallbackOf(i) is not None
                    for i in range(len(self.mcaIntData))):     # #366; beside the fallback too (#407)
                col=min(self.ui.mcaXAxisComboBox.currentIndex(),2)
                fluorescence.save_flu_limits(self.saveFileName,self.mcaIntData,self.mcaLineLimits[0],
                                             self.mcaLineLimits[1],self.command,x=('frame','qz','energy')[col])
                files.append(self.saveFileName+'_flu_limits.txt')
            if len(self.mcaIntData) and self.mcaWidthErrOf(0) is not None:     # #420: dI_width apart, as scripting
                col=min(self.ui.mcaXAxisComboBox.currentIndex(),2)
                fluorescence.save_flu_width(self.saveFileName,self.mcaIntData,self.mcaLineWidthErr[0],
                                            self.mcaLineWidthErr[1],self.command,x=('frame','qz','energy')[col])
                files.append(self.saveFileName+'_flu_width.txt')
            pu=getattr(self,'mcaLinePileup',None)            # #421: the factors and their error from tau, apart
            if (pu is not None and getattr(self,'mcaLimitsRows',None) is self.mcaIntData
                    and len(pu.sum_factor)==len(self.mcaIntData)):   # not after a merge or a row deleted
                col=min(self.ui.mcaXAxisComboBox.currentIndex(),2)
                pileup.save_factors(self.saveFileName,self.mcaIntData,pu,str(self.command),
                                    x=('frame','qz','energy')[col])
                files.append(self.saveFileName+'_flu_pileup.txt')
            if len(self.mcaIntData) and len(self.mcaIntData[0])>=7:   # F110: XeRay beside (rows may be an array)
                col=min(self.ui.mcaXAxisComboBox.currentIndex(),2)
                with open(self.saveFileName+'_flu_xeray.txt','w') as f2:
                    f2.write('#'+str(self.command)+(
                        ' -- XeRay\'s fit (the _flu.txt beside it holds the reader\'s)\n' if not getattr(
                            self,'mcaMainCombined',False) else      # the review's M2: under Combined, say where each is
                        ' -- XeRay\'s fit of the sum (the _flu.txt beside it holds Combined; the reader\'s fit of the '
                        'sum is in %s_sum_flu.txt)\n' % os.path.basename(self.saveFileName)))
                    for r in self.mcaIntData:
                        if np.isfinite(r[5]):                 # an accepted single fit has no XeRay fit
                            f2.write(str(r[col])+'\t'+str(r[5])+'\t'+str(r[6])+'\n')
                pm=self.mcaPymcaAligned()
                if pm is not None:                                 # the PyMca option (owner, 2026-11-29)
                    fluorescence.save_flu_pymca(self.saveFileName,self.mcaIntData,self.mcaPymca,self.command,
                                                x=('frame','qz','energy')[col])
                    files.append(self.saveFileName+'_flu_pymca.txt')
                self.exportNotice(files,existed)
            else:
                self.exportNotice([f for f in files if not f.endswith('_flu_xeray.txt')],existed)
            self.scriptLine(self.fluorescenceScript(self.saveFileName,export=True))
        except Exception as e:      # said, not printed to a console nobody sees (release push, 2026-11-26)
            self.notify('The fluorescence integrals were not exported: %s' % e,title='Export')
                
    def fluorescenceScript(self,name,export=False,sum_rows=False):
        """The lss_core call for the last fluorescence export, when there is one. ``export``: the Script pane's line
        of an export, which also says, in a comment, that the per-element results written beside it are not scripted
        (#570); the workbook's recipe of the sum leaves it out, so that it is the same with the preference on or off.
        Rows that are Combined (the main result, mcaMainCombine) and rows of Model 'per-element' or 'fit-lines' are
        remade through the one entry, from the preset (#809 item 2: fitlines.recipe_line, elements=True where the
        elements were fitted); ``sum_rows``: the recipe of the sum's rows kept beside Combined's."""
        lf=getattr(self,'mcaLinesFit',None)
        combined=bool(getattr(self,'mcaMainCombined',False)) and not sum_rows
        if combined and not fitlines.engine_route((lf or {}).get('preset'),True):
            return '# these intensities are Combined, the per-element fits added (the main result); not scriptable yet'
        why=fitlines.remake_refusal(lf,combined)   # the review's B2 of #739 step 9, narrowed by #809 item 2
        if why:
            if combined:
                return '# these intensities are Combined, the per-element fits added (the main result); %s' % why
            model=mcapresets.validate(lf['preset'])[0]['fit']['model']
            return "# these intensities are the %r model's; %s" % (model,why)
        if not getattr(self,'mcaSumScript',None):
            return '# these intensities came from peak fits or were edited; not scriptable yet'
        scans,lo,hi,complete=self.mcaSumScript
        if not complete:
            return '# only some spectra were selected; not scriptable yet'
        mon=self.mcaMonitor()
        calib=None
        if self.ui.mcaCalibCheckBox.checkState()==0:
            calib=(float(self.ui.mcaCalibConLineEdit.text()),float(self.ui.mcaCalibLinLineEdit.text()),
                   float(self.ui.mcaCalibQuaLineEdit.text()))
        absfac=None
        if mon!='None' and any(self.mcaAbsorber.get(i) for i in self.selectedMcaScanNums):
            absfac=getattr(self,'mcaAbsfacUsed',ABSFAC_10KEV)   # always: the script default follows the energy (2026-11-29)
        chans=self.mcaChannels() if self.mcaChannels() and any('Channels' in self.mcaPar[i]
                                                                for i in self.selectedMcaScanNums) else None
        kw=fitlines.fluorescence_keywords((lo,hi),monitor=None if mon=='None' else mon,calibration=calib,
                                          errors=self.errorModel,absfac=absfac,
                                          gain=getattr(self,'mcaGainUsed',False) or None,channels=chans,
                                          monitor_doubt=getattr(self,'mcaDoubtUsed',None),    # #621
                                          elements=fitlines.recipe_elements(lf,combined))     # #809 item 2
        x=['frame','qz','energy'][self.ui.mcaXAxisComboBox.currentIndex()]
        head='from lss_core import absorbers\n' if isinstance(getattr(self,'mcaAbsfacUsed',None),absorbers.Foils) else ''
        lines=''
        if lf:                  # after Fit lines (#145): the same fit, the reader's first and XeRay's beside
            head+='from lss_core.fitcore import peaks\n'
            pm=self.mcaPymcaAligned()
            beside=(self.mcaPymca['group'],self.mcaPymca.get('mode')) if pm is not None else None
            lines=fitlines.recipe_line(lf,beside,combined=combined)
        merges=''.join('flu.merge(%r, x=%r)\n' % m for m in getattr(self,'mcaMerges',[]))
        elements=''
        if export and self.prefs.get('mca_elements',False) and self.mcaElementsPaired() is not None:     # #570
            elements=('\n# the per-element results (_flu_combined.txt and _flu_elements.txt, the fit code\'s method) '
                      'are not scripted yet')
        return head+'flu = exp.fluorescence(%r, %s)\n%s%sflu.save(%r, x=%r)%s' % (scans,', '.join(kw),lines,merges,name,
                                                                                  x,elements)

    def addMcaFiles(self): #add mca files with integral intensity in the list
        f=QFileDialog.getOpenFileNames(caption='Select Multiple Files to import', directory=self.directory)[0]
        self.mcafiles=self.mcafiles+list(map(str, f))
        self.mcafnames=[]
        self.ui.mcaFileListWidget.clear()
        for i in range(len(self.mcafiles)):
            s=str(self.mcafiles[i])
            self.mcafnames.append(s[s.rfind('/')+1:])
            self.ui.mcaFileListWidget.addItem('#'+str(i+1)+'\t'+self.mcafnames[i])

    def removeMcaFiles(self):
        items=self.ui.mcaFileListWidget.selectedItems()
        for item in items:
            self.mcafnames.pop(self.ui.mcaFileListWidget.row(item))
            self.mcafiles.pop(self.ui.mcaFileListWidget.row(item))
        self.ui.mcaFileListWidget.clear()
        for i in range(len(self.mcafnames)):
            self.ui.mcaFileListWidget.addItem('#'+str(i+1)+'\t'+self.mcafnames[i])    
    
    def updateSelectedMcaFiles(self):
        selectedmcafiles=self.ui.mcaFileListWidget.selectedItems()
        self.selectedmcafiles_rows=[]
        for item in selectedmcafiles:
            self.selectedmcafiles_rows.append(self.ui.mcaFileListWidget.row(item))
        self.updateMcaIntPlot()

    def initPaneHost(self):
        """The tab area and the bottom panes in one inner window (D59, owner
        2026-11-22/23): the panes sit under the tabs only, so the selection
        panel on the left keeps the window's full height. The tab widget moves
        out of the main splitter into the inner window, which takes its place."""
        pw=self.ui.PlotWidget
        split=pw.parentWidget()
        at=split.indexOf(pw)
        host=QMainWindow(self)
        host.setObjectName('paneHost')
        host.setWindowFlags(Qt.Widget)
        host.setDockOptions(QMainWindow.AnimatedDocks|QMainWindow.AllowTabbedDocks)
        host.setCentralWidget(pw)
        split.insertWidget(at,host)
        for k in range(split.count()):           # the tab area takes the extra width, as the tab widget did
            split.setStretchFactor(k,1 if k==at else 0)
        self.paneHost=host

    # ---- F95 B10 (owner, Q-UI-B10: "dock the frequent ones"): the burn test, the worksheet, the fit options ----

    DOCK_AREAS={'burn':'bottom','worksheet':'right','cutfit':'right','mcafit':'right'}
    DOCK_NAMES={'burn':'burnDock','worksheet':'worksheetDock','cutfit':'cutfitDock','mcafit':'mcafitDock'}   # built when first shown

    def dockWindow(self,key,dialog):
        """Show ``dialog`` (built as before, still the same object for the code
        that uses it) in a dock beside the tab area: the burn test under it,
        tabbed with the panes (it is wide); the worksheet and the fit options
        on the right, tabbed together. The dialog sits in a scroll area, so a
        dock never forces the window wider; a double-click on its title floats
        it as a window of its own. Its Close (or Esc) hides the dock."""
        from PyQt5.QtWidgets import QDockWidget, QScrollArea
        host=getattr(self,'paneHost',None) or self
        docks=self.__dict__.setdefault('docks',{})
        dock=docks.get(key)
        area=Qt.BottomDockWidgetArea if self.DOCK_AREAS.get(key)=='bottom' else Qt.RightDockWidgetArea
        if dock is None:
            dock=QDockWidget(dialog.windowTitle(),self)
            dock.setObjectName(self.DOCK_NAMES.get(key,'%sDock' % key))
            dock.setAllowedAreas(Qt.AllDockWidgetAreas)
            scroll=QScrollArea(dock)
            scroll.setObjectName('%sDockScrollArea' % key)
            scroll.setWidgetResizable(True)
            dock.setWidget(scroll)
            host.addDockWidget(area,dock)
            setattr(self,dock.objectName(),dock)
            near=[d for k,d in docks.items() if host.dockWidgetArea(d)==area]
            if area==Qt.BottomDockWidgetArea:      # with the panes on show (hidden ones form no tabs)
                near=[d for d in (getattr(self,'messageDock',None),getattr(self,'scriptDock',None)) if d is not None]+near
            near=[d for d in near if d.isVisible()]
            if near:
                host.tabifyDockWidget(near[0],dock)
            docks[key]=dock
            first=True
        else:
            first=False
        scroll=dock.widget()
        if scroll.widget() is not dialog:
            old=scroll.takeWidget()
            if old is not None:
                old.hide()
                old.deleteLater()
            dialog.setWindowFlags(Qt.Widget)
            scroll.setWidget(dialog)
            dialog.finished.connect(lambda *_a,d=dock: d.hide())
        dock.setWindowTitle(dialog.windowTitle())
        dialog.show()
        dock.show()
        dock.raise_()
        if first:                    # room to work in: the burn plot 460 px high, the side panels 520 px wide
            if area==Qt.BottomDockWidgetArea:
                host.resizeDocks([dock],[460],Qt.Vertical)
            else:
                host.resizeDocks([dock],[520],Qt.Horizontal)
        self.dockShown.emit(key)     # #884: the layout's classic GID tab shows the worksheet and fit options itself
        return dock

    def initMessagePane(self):
        """A dock at the bottom of the window that collects messages.

        Messages used to be modal dialogs that had to be clicked away. They
        are now appended here, written to the log, and the pane is raised;
        nothing blocks.
        """
        self.messages=[]   # (time string, title, text) of everything shown
        self.messageDock=QDockWidget('Messages',self)
        self.messageDock.setObjectName('messageDock')
        self.messageDock.setAllowedAreas(Qt.BottomDockWidgetArea|Qt.TopDockWidgetArea)
        self.messageView=QPlainTextEdit(self.messageDock)
        self.messageView.setObjectName('messageView')
        self.messageView.setReadOnly(True)
        self.messageView.setMaximumBlockCount(2000)
        self.messageView.setMinimumHeight(60)
        self.messageDock.setWidget(self.messageView)
        self.paneHost.addDockWidget(Qt.BottomDockWidgetArea,self.messageDock)
        self.messageDock.hide()   # opened with the Messages button of the status bar (#301; Q11 opened it on warnings)

    def initScriptPane(self):
        """A dock showing, for actions that have one, the Python that does the
        same thing with lss_core (docs/SCRIPTING.md), ready to copy (F48)."""
        self.scriptDock=QDockWidget('Script',self)
        self.scriptDock.setObjectName('scriptDock')
        self.scriptView=QPlainTextEdit(self.scriptDock)
        self.scriptView.setObjectName('scriptView')
        self.scriptView.setReadOnly(True)
        self.scriptView.setPlainText('from lss_core.experiment import Experiment\n')
        self.scriptDock.setWidget(self.scriptView)
        self.paneHost.addDockWidget(Qt.BottomDockWidgetArea,self.scriptDock)
        self.paneHost.tabifyDockWidget(self.messageDock,self.scriptDock)
        self.scriptDock.hide()   # View > Script only; it never shows itself (D59)

    def initErrorPane(self):
        """A dock with the error model (lss_core.errors). 'Legacy' gives the
        numbers the program always gave; 'Budget' applies the monitor's
        uncertainty once to each whole sum. The monitor model: a Gaussian of
        fixed relative sigma (default 0.04 %, owner 2026-11-17), a Student t,
        or the counting form f^2 + (dark/M)^2 + 1/(g M)."""
        self.errorModel=errmod.DEFAULT       # budget, counting part x 1.12, since 2026-11-28 (the owner; #204)
        if self.lowBackground()!=self.errorModel.low_background:     # #448: the preference
            from dataclasses import replace as _replace
            self.errorModel=_replace(self.errorModel,low_background=self.lowBackground())
        self.pilatus.errors=self.errorModel
        self.errorDock=QDockWidget('Errors',self)
        self.errorDock.setObjectName('errorDock')
        w=QWidget(self.errorDock)
        form=QFormLayout(w)
        self.errorModeComboBox=QComboBox(w)
        self.errorModeComboBox.setObjectName('errorModeComboBox')
        self.errorModeComboBox.addItems(['Legacy','Budget'])
        self.errorModeComboBox.setCurrentIndex(1 if self.errorModel.budget else 0)
        addendumtip.tip(self.errorModeComboBox,'Budget applies the monitor term once per sum; Legacy gives the numbers the program always gave.',
                        'main.error-model')
        form.addRow('Error model',self.errorModeComboBox)
        self.countingScaleLineEdit=QLineEdit(repr(self.errorModel.counting_scale),w)
        self.countingScaleLineEdit.setObjectName('countingScaleLineEdit')
        self.countingScaleLineEdit.setValidator(QDoubleValidator(0.01,100.0,6,self.countingScaleLineEdit))
        addendumtip.tip(self.countingScaleLineEdit,'Budget only: multiplies the counting part of each reflectivity point\'s error.',
                        'main.counting-scale')
        self.countingScaleLineEdit.editingFinished.connect(self.setErrorModel)
        self.countingScaleLabel=QLabel('Counting scale',w)
        form.addRow(self.countingScaleLabel,self.countingScaleLineEdit)
        self.excessFractionLineEdit=QLineEdit(repr(100.0*self.errorModel.excess_fraction),w)
        self.excessFractionLineEdit.setObjectName('excessFractionLineEdit')
        self.excessFractionLineEdit.setValidator(QDoubleValidator(0.0,50.0,6,self.excessFractionLineEdit))
        addendumtip.tip(self.excessFractionLineEdit,'Budget only: adds this fraction (in %) of each reflectivity point to its error, in quadrature.',
                        'main.excess-fraction')
        self.excessFractionLineEdit.editingFinished.connect(self.setErrorModel)
        self.excessFractionLabel=QLabel('Excess fraction (%)',w)
        form.addRow(self.excessFractionLabel,self.excessFractionLineEdit)
        self.monitorKindComboBox=QComboBox(w)
        self.monitorKindComboBox.setObjectName('monitorKindComboBox')
        self.monitorKindComboBox.addItems(['Gaussian','Student t','Counting'])
        addendumtip.tip(self.monitorKindComboBox,'The model of the Monc monitor\'s uncertainty that Budget uses.','main.monitor-model')
        form.addRow('Monitor model',self.monitorKindComboBox)
        m=self.errorModel.monitor
        self.errorFields={}
        self.errorFieldLabels={}
        for name,label,value,tip in (
                ('sigma','Monitor sigma (%)',100*m.sigma,'relative standard deviation of one Monc reading, in percent'),
                ('sigma_scan','Scan scatter (%)',100*m.sigma_scan,"the scan's own relative Monc scatter, in percent\n"
                                                                  '(0.039 when unknown)'),
                ('width','t width',m.width,'scale of the Student t = width x scan scatter\n'
                                           '(about 0.94; 0.86 to 1.01 across data sets)'),
                ('nu','t nu',m.nu,'degrees of freedom of the Student t (> 2; about 4)'),
                ('f','Floor f',m.f,'fractional monitor uncertainty that does not fall with counts'),
                ('sigma_dark','Dark sigma',m.sigma_dark,'scatter of the monitor dark counts in one frame (counts)'),
                ('g','Quanta per count g',m.g,'true quanta per recorded monitor count (1: Poisson on the counts)')):
            e=QLineEdit(repr(value),w)
            e.setObjectName('errorModel_'+name)
            e.setToolTip(tip)
            e.setValidator(QDoubleValidator(0.0,1e12,12,e))
            e.editingFinished.connect(self.setErrorModel)
            self.errorFields[name]=e
            lab=QLabel(label,w)
            self.errorFieldLabels[name]=lab
            form.addRow(lab,e)
        self.errorModelLabel=QLabel(w)
        self.errorModelLabel.setObjectName('errorModelLabel')
        self.errorModelLabel.setWordWrap(True)
        form.addRow(self.errorModelLabel)
        self.errorModeComboBox.currentIndexChanged.connect(self.setErrorModel)
        self.monitorKindComboBox.currentIndexChanged.connect(self.setErrorModel)
        self.errorDock.setWidget(w)
        self.paneHost.addDockWidget(Qt.BottomDockWidgetArea,self.errorDock)
        self.paneHost.tabifyDockWidget(self.messageDock,self.errorDock)
        self.errorDock.hide()
        view=QMenu('View',self.ui.menuBar)    # before Help, as in the Experiment layout (the flip, 2026-12-24)
        self.ui.menuBar.insertMenu(self.ui.menuHelp.menuAction(),view)
        view.setObjectName('menuView')
        shown=set(self.prefs.get('panes_shown',[]) or [])
        for dock in (self.messageDock,self.scriptDock,self.errorDock):
            act=dock.toggleViewAction()
            addendumtip.tip(act,'Shows or hides the %s pane, under the tabs.' % dock.windowTitle(),
                            'main.view-'+dock.windowTitle().lower())
            act.triggered.connect(lambda on,d=dock: self.rememberPane(d,on))   # the user's choice only
            view.addAction(act)
            if dock.objectName() in shown:
                dock.show()
        view.addSeparator()
        from PyQt5.QtWidgets import QAction
        act=QAction('Residuals above fits',self)
        act.setObjectName('actionFitResiduals')
        act.setCheckable(True)
        act.setChecked(self.fitResidualsShown())
        addendumtip.tip(act,'Shows a small panel of residuals above each plot that shows a fit.','main.fit-residuals')
        act.toggled.connect(self.setFitResiduals)
        view.addAction(act)
        self.fitResidualsAction=act
        view.addSeparator()
        exp=QAction('Switch to the Experiment layout',self)
        exp.setObjectName('actionExperimentLayouts')
        addendumtip.tip(exp,'Shows the Experiment layout on this file instead of this window, and starts in it next '
                        'time.','main.experiment-layouts')
        exp.triggered.connect(lambda: self.switchToLayout())
        view.addAction(exp)
        self.experimentLayoutsAction=exp
        self.showErrorModel()

    def rememberPane(self,dock,on):
        """Keep the panes the user showed from the View menu (D59)."""
        shown=set(self.prefs.get('panes_shown',[]) or [])
        (shown.add if on else shown.discard)(dock.objectName())
        self.setPreference('panes_shown',sorted(shown))

    def lowBackground(self):
        """#448: background counts per box below which a reflectivity point's boxes get one count more
        (Preferences, 'ref_low_background'; 3.5 by default, so a mean of 3 is in; 0: off)."""
        try:
            v=float(self.prefs.get('ref_low_background',errmod.LOW_BACKGROUND))
        except (TypeError,ValueError):
            return errmod.LOW_BACKGROUND
        return v if v>=0 else errmod.LOW_BACKGROUND

    def showErrorModel(self):
        """Enable the fields the chosen monitor model uses; describe the model."""
        kind=('gaussian','student_t','counting')[self.monitorKindComboBox.currentIndex()]
        used={'gaussian':('sigma',),'student_t':('sigma_scan','width','nu'),'counting':('f','sigma_dark','g')}[kind]
        for name,e in self.errorFields.items():
            e.setEnabled(name in used)
            self.errorFieldLabels[name].setEnabled(name in used)
        for wdg in (self.countingScaleLineEdit,self.countingScaleLabel,self.excessFractionLineEdit,self.excessFractionLabel):
            wdg.setEnabled(self.errorModeComboBox.currentIndex()==1)
        text=self.errorModel.describe()
        if not self.errorModel.budget:
            text+='. The monitor model below is used when Budget is chosen.'
        self.errorModelLabel.setText(text)

    def setErrorModel(self):
        """Read the Errors pane into self.errorModel; applies to what is
        computed from now on (what is on show is recomputed where cheap)."""
        defaults=MonitorModel()
        vals={}
        for name,e in self.errorFields.items():
            try:
                vals[name]=float(e.text())
            except ValueError:
                vals[name]=getattr(defaults,name)*(100 if name in ('sigma','sigma_scan') else 1)
                e.setText(repr(vals[name]))
        vals['sigma']=vals['sigma']/100.0
        vals['sigma_scan']=vals['sigma_scan']/100.0
        if vals['g']<=0:
            vals['g']=defaults.g
            self.errorFields['g'].setText(repr(defaults.g))
        if vals['nu']<=2:
            vals['nu']=defaults.nu
            self.errorFields['nu'].setText(repr(defaults.nu))
            self.notify('A Student t needs nu > 2 for a finite variance; nu was reset to %g.' % defaults.nu,
                        title='Errors',level='info')
        vals['kind']=('gaussian','student_t','counting')[self.monitorKindComboBox.currentIndex()]
        mode='budget' if self.errorModeComboBox.currentIndex()==1 else 'legacy'
        try:
            scale=float(self.countingScaleLineEdit.text())
        except ValueError:
            scale=errmod.DEFAULT_COUNTING_SCALE
        if not scale>0:
            scale=errmod.DEFAULT_COUNTING_SCALE
        self.countingScaleLineEdit.setText(repr(scale))
        try:
            frac=float(self.excessFractionLineEdit.text())/100.0
        except ValueError:
            frac=errmod.DEFAULT_EXCESS_FRACTION
        if not 0.0<=frac<0.5:
            frac=errmod.DEFAULT_EXCESS_FRACTION
        self.excessFractionLineEdit.setText(repr(100.0*frac))
        new=ErrorModel(mode,MonitorModel(**vals),scale if mode=='budget' else 1.0,self.lowBackground(),
                       frac if mode=='budget' else 0.0)
        if new==self.errorModel:
            self.showErrorModel()
            return
        self.errorModel=new
        self.updateBadges()
        self.pilatus.errors=new
        self.showErrorModel()
        if not getattr(self,'restoringSettings',False):   # #145: the restore lists every change in one message
            self.notify('Error model: '+new.describe()+'. Spectra and background-subtracted images on show are '
                    'recomputed; other results apply it the next time they are computed.',
                    title='Errors',level='info')
        # what is on show was normalised under the old model: redo it
        if len(self.selectedMcaScanNums)>0 and getattr(self,'mcaData',None):
            self.updateMcaPlotData()
        if self.det=='Pilatus' and len(self.selectedPilFramesNums)>0 and len(self.ui.backgroundListWidget.selectedItems())>0:
            self.pilSelectedScanChanged()

    def noteMixedAbsorbers(self,absnums,what):
        """Frames taken at different absorber settings are being combined on
        the nominal factor absfac**n, which is not measured (Ref Patch measures
        the scale instead; owner, 2026-11-17). Monc is upstream of the
        absorbers (owner), so it does not see them. Say so, once per
        combination."""
        n=sorted(set(int(a) for a in absnums))
        if len(n)<2:
            return
        key=(what,tuple(n),repr(self.absfac))
        seen=self.__dict__.setdefault('_absorberNotes',set())
        if key in seen:
            return
        seen.add(key)
        if isinstance(self.absfac,absorbers.Foils):
            self.notify('%s combines frames taken at absorber settings %s (SPEC #A), scaled by the calibrated foils '
                        '(File > Preferences).' % (what,', '.join(map(str,n))),title='Absorbers',level='info')
            return
        self.notify('%s combines frames taken at absorber settings %s (SPEC #A), scaled by the nominal factor %g '
                    'per unit; Monc is upstream of the absorbers, so only this unmeasured factor puts them on one '
                    'scale.' % (what,', '.join(map(str,n)),self.absfac),title='Absorbers',level='info')

    def scriptLine(self,text):
        """Append Python to the Script pane and the log."""
        self.log.info('script: %s',text.replace('\n',' | '))
        try:
            self.scriptView.appendPlainText(text)   # the pane does not show itself (D59)
        except RuntimeError:
            pass

    def messageStamp(self):
        """The clock time a message is stamped with (the screenshot tool pins
        it, so that its pictures are the same from run to run)."""
        return time.strftime('%H:%M:%S')

    @heartbeat.timed('Messages: notify')
    def notify(self,text,title='Warning',level='warning',show=None):
        """Tell the user something without stopping them, and log it. Every message is kept in the Messages
        pane. A warning or an error goes to the message row beside the badges, its red dot flashing twice;
        the pane no longer opens by itself (the owner, 2026-11-30, #301; before, Q11 opened it on warnings).
        An 'info' notice shows in the status bar for a moment. ``show`` overrides the level."""
        text=str(text)
        stamp=self.messageStamp()
        self.messages.append((stamp,title,text))
        getattr(self.log,level,self.log.warning)('%s: %s',title,text.replace('\n',' | '))
        if show is None:
            show=level in ('warning','error','critical')
        try:
            self.messageView.appendPlainText(stamp+'  '+text.replace('\n','\n          '))
            if show:
                self.showLastMessage(stamp,text,level)
            else:
                self.ui.statusBar.showMessage(text.split('\n')[0],8000)
        except RuntimeError:   # window already being destroyed
            pass
        try:
            self.notified.emit(text,level)    # #884: the layout's classic GID page says it while this window is hidden
        except RuntimeError:
            pass

    FLASH_MS=333          # #301: the dot on 333 ms, off 333 ms, twice: 1.5 Hz

    def initMessageRow(self):
        """#301 (the owner, 2026-11-30): "Put the error messages in the same row as the GUI badges with a pop-up
        button to enlarge the terminal/warning outputs. Do not auto-expand the warning terminal, just flash a red
        circle twice at ~1.5 Hz next to the new error message in that bottom row." In the status bar, left of the
        badges: a dot, the latest warning or error (its whole text in the tooltip) and a Messages button."""
        from PyQt5.QtWidgets import QLabel, QToolButton
        sb=self.ui.statusBar
        dot=QLabel(sb)
        dot.setObjectName('messageDotLabel')
        dot.setFixedSize(12,12)
        dot.setToolTip('Flashes twice when a new warning or error arrives')
        lab=QLabel(sb)
        lab.setObjectName('lastMessageLabel')
        lab.setMinimumWidth(120)
        lab.setMaximumWidth(700)
        lab.setStyleSheet('QLabel { color: #a40000; }')
        lab.setToolTip('The latest warning or error. Every message, with its time, is in the Messages pane '
                       '(the button on the right)')
        btn=QToolButton(sb)
        btn.setObjectName('messagesToolButton')
        btn.setText('Messages \u25b4')
        btn.setAutoRaise(True)
        addendumtip.tip(btn,'Open or close the Messages pane: every message of this session, with its time.','main.messages')
        btn.clicked.connect(self.toggleMessagesPane)
        for wdg in (dot,lab,btn):
            sb.addPermanentWidget(wdg)
        self.messageDotLabel,self.lastMessageLabel,self.messagesToolButton=dot,lab,btn
        self.messageFlashSteps=0
        self.messageFlashTimer=QTimer(self)
        self.messageFlashTimer.setInterval(self.FLASH_MS)
        self.messageFlashTimer.timeout.connect(self.messageFlashStep)
        self.messageDotOn(False)

    def messageDotOn(self,on):
        self.messageDotLabel.setStyleSheet('QLabel { background: %s; border-radius: 6px; }'
                                           % ('#d62728' if on else 'transparent'))
        self.messageDotOnNow=bool(on)

    def messageFlashStep(self):
        """One step of the flash after the first on: off, on, off (two flashes in all), then the dot stays off."""
        self.messageFlashSteps-=1
        self.messageDotOn(self.messageFlashSteps%2==1)
        if self.messageFlashSteps<=0:
            self.messageFlashTimer.stop()
            self.messageDotOn(False)

    def showLastMessage(self,stamp,text,level):
        """The message row: the first line of the latest warning or error, elided to the room there, its whole
        text in the tooltip; the dot flashes twice."""
        lab=getattr(self,'lastMessageLabel',None)
        if lab is None:
            return
        first=text.split('\n')[0]
        lab.setText(lab.fontMetrics().elidedText(first,Qt.ElideRight,max(lab.maximumWidth()-8,60)))
        lab.setToolTip('%s  %s\n\nEvery message, with its time, is in the Messages pane (the button on the right).'
                       % (stamp,text))
        self.lastMessageText=text
        self.messageFlashSteps=3                # on now; then off, on, off: two flashes
        self.messageDotOn(True)
        self.messageFlashTimer.start()

    def toggleMessagesPane(self):
        """The Messages button: the pane open (a third of the window high, at least) and in front, or closed."""
        d=self.messageDock
        if d.isVisible() and not d.visibleRegion().isEmpty():
            d.hide()
            self.messagesToolButton.setText('Messages \u25b4')
            return
        d.show()
        d.raise_()
        try:
            self.paneHost.resizeDocks([d],[max(d.height(),self.height()//3)],Qt.Vertical)
        except Exception:
            pass
        self.messageView.verticalScrollBar().setValue(self.messageView.verticalScrollBar().maximum())
        self.messagesToolButton.setText('Messages \u25be')

    def reportFailure(self,text):
        """Called by the process-wide exception handler (reader_log)."""
        # the traceback is logged separately; the error goes to the message row, its dot flashing (#301)
        self.notify(text,title='Error',level='info',show=True)
        lay=self.layoutOnShow()         # the flip: this window hidden, its layout on show says it as well
        if lay is not None:
            lay.say(text,warning=True)

    def sessionContext(self):
        """What was loaded and selected; added to every logged exception."""
        def short(name):
            value=getattr(self,name,None)
            if value is None:
                return None
            try:
                value=[int(v) for v in value]
            except (TypeError,ValueError):
                pass
            text=str(value)
            return text if len(text)<200 else text[:200]+'...'
        return {'SPEC file':self.specFileName,
                'beamline':getattr(self,'beamline',None),
                'detector':getattr(self,'det',None),
                'tab':self.ui.PlotWidget.tabText(self.ui.PlotWidget.currentIndex()),
                'selected scans':short('selectedScanNums'),
                'selected frames':short('selectedPilFramesNums'),
                'selected spectra':short('selectedMcaScanNums')}

    def messageBox(self,text,title='Warning'):
        if title=='About':   # the one message that is a deliberate dialog
            mesgbox=QMessageBox(self)
            mesgbox.setText(text)
            mesgbox.setWindowTitle(title)
            mesgbox.exec_()
            return
        self.notify(text,title)
    
    def updateProgress(self):
        self.progressDialog.setValue(self.progressDialog.value()+1)

    # ---- #398: the status bar's percent complete (statusprogress, lss_core.progress) ----

    def initStatusProgress(self):
        """The progress widget in the status bar (label, percent bar, Cancel; hidden when nothing runs) and the
        timer that polls lss_core.progress.tracked() for it from this thread, every 100 ms."""
        self.statusProgress=statusprogress.StatusProgress(self.ui.statusBar)
        self.ui.statusBar.addPermanentWidget(self.statusProgress)
        self.statusProgressTimer=QTimer(self)
        self.statusProgressTimer.setInterval(100)
        self.statusProgressTimer.timeout.connect(self.statusProgress.refresh)
        self.statusProgressTimer.start()
        self.progressRepaintAt=0.0
        self.waitingForTask=0          # waitForTask's depth: live updates and remakes wait for it to end
        self.backgroundLabels=set()

    def startProgress(self,label,total=None,text=''):
        """A tracked Progress for a loop that runs in this thread: the status bar shows it until it is finished
        (call finishProgress, in a finally). Step it with stepProgress."""
        p=progressmod.Progress(label,total=total,text=text,track=True)
        self.statusProgress.refresh()
        return p

    def repaintProgress(self,force=False):
        """Redraw the status bar at once, at most every 100 ms (a loop in this thread stays cheap). It handles no
        events: a loop in this thread handles them only where it did before #398 (its loading window, for Abort),
        so that no timer runs in the middle of it. Handling them here let the live and remake timers run inside a
        frame read, and a remade burn went unshown (test_gui_live under CPU load, 2026-12-03). A wait for a worker
        thread handles them (waitForTask)."""
        now=time.monotonic()
        if force or now-self.progressRepaintAt>=0.1:
            self.progressRepaintAt=now
            sp=self.statusProgress
            sp.refresh()
            if sp.isVisible():
                sp.layout().activate()           # parts just shown get their places without the event loop
                sp.repaint()

    def stepProgress(self,p,n=1,text=None):
        """One more unit of ``p`` done; True when the user pressed Cancel in the status bar (the loop stops, as
        for Abort in its loading window)."""
        if p is None:
            return False
        try:
            p.step(n,text)
        except progressmod.Cancelled:
            return True
        self.repaintProgress()
        return p.cancelled

    def finishProgress(self,p):
        if p is not None:
            p.finish()
            self.statusProgress.refresh()

    def runInBackground(self,label,fn,*args,process=False,on_partial=None,soft_stop_s=None,keep_task=False,**kwargs):
        """Run ``fn(progress, *args, **kwargs)`` on a worker thread (lss_core.progress.BackgroundTask: no Qt
        object may be touched in it) while this window keeps handling events and the status bar shows its
        progress with a Cancel button; returns the result, or raises what ``fn`` raised (``progressmod.Cancelled``
        when cancelled), so that callers and tests stay synchronous. The same ``label`` pressed again while it
        runs is refused (a notice) and ``statusprogress.BUSY`` returned. ``process``: in a process of its own
        (lss_core.procjob: ``fn`` module-level, its arguments and result pickle), so that a long fit holding the GIL
        does not slow the window, and Cancel ends it at once; a thread when worker processes are off. The task is
        ``backgroundTasks[label]`` while it runs. ``on_partial``: given what the task emitted since its last call
        (waitForTask). ``soft_stop_s`` (not passed to ``fn``): in a process, Cancel asks the job to stop and waits that
        long for its partial result (procjob.ProcessTask); None, Cancel ends the process at once. ``keep_task`` (not
        passed to ``fn``): the ended task is left in ``endedTasks[label]``, for the caller to read how it ended (its
        ``progress.cancelled``, a ProcessTask's ``stopped``)."""
        if label in self.backgroundLabels:
            self.notify('%s is already running; wait for it or press Cancel in the status bar.' % label,
                        title=label,level='info')
            return statusprogress.BUSY
        self.backgroundLabels.add(label)
        task=(procjob.start(fn,args,kwargs,label=label,soft_stop_s=soft_stop_s) if process else
              progressmod.BackgroundTask(fn,args,kwargs,label=label))
        tasks=self.__dict__.setdefault('backgroundTasks',{})
        tasks[label]=task
        try:
            self.waitForTask(task,on_partial=on_partial)
        finally:
            self.backgroundLabels.discard(label)
            tasks.pop(label,None)
            if keep_task:
                self.__dict__.setdefault('endedTasks',{})[label]=task
        return task.get()

    PARTIAL_EVERY_S=0.15      # s between two calls of waitForTask's on_partial: a drawing at most this often

    def waitForTask(self,task,dialog=None,on_partial=None):
        """Wait in this thread for ``task`` (a progressmod.BackgroundTask), handling events every 20 ms: the window
        paints, and Cancel in the status bar or Abort in ``dialog`` (a loading window) stops the task. Live
        updates and remakes wait meanwhile for their next tick (liveTick, collectRemakes), because the caller is
        in the middle of its work. Left by an exception, the task is cancelled (it stops at its next step).
        ``on_partial(items)``: what the task emitted since the last call (``progress.emit``: one spectrum's fit, say),
        at most every PARTIAL_EVERY_S, so that the window draws results as they come (owner, 2026-12-08: "Original
        LSS-reader showed the data and then the fit as it was being done"). What is left when the task ends is not
        handed over: the caller shows the result. A callback that raises is logged and not called again; the task
        runs on. Before each call the events are handled once more (#743 step 3), so that a drawing made in the last
        pass and the callback's own never run back to back."""
        self.waitingForTask=getattr(self,'waitingForTask',0)+1
        last=time.monotonic()
        try:
            # #743's heartbeat: the loop's waits are charged to no section, and what it handles to itself
            with heartbeat.event_loop():
                while not task.wait(0.02):
                    if dialog is not None and dialog.wasCanceled():
                        task.cancel()
                    with heartbeat.section('Status bar: progress refreshed'):
                        self.statusProgress.refresh()
                    if on_partial is not None and time.monotonic()-last>=self.PARTIAL_EVERY_S:
                        got=self.taskPartials(task)
                        if got:
                            # #743 step 3: a pass of the event loop first, so that a drawing the last pass made (the
                            # Fit check's full draw at the live start) and this one never run back to back without
                            # the window's own events between them
                            QApplication.processEvents()
                            try:
                                on_partial(got)
                            except Exception:
                                self.log.exception('%s: a result could not be shown as it came',
                                                   getattr(task,'label','task'))
                                on_partial=None
                        last=time.monotonic()
                    QApplication.processEvents()
        finally:
            self.waitingForTask-=1
            if not task.done:
                task.cancel()
        self.statusProgress.refresh()

    @staticmethod
    def taskPartials(task):
        """What ``task`` emitted and nobody took yet, in order, taken: a process job's ``partials`` (lss_core.procjob),
        a thread's on its progress."""
        q=task.partials if hasattr(task,'partials') else getattr(task.progress,'partials',None)
        out=[]
        while q:
            out.append(q.popleft())
        return out

    def prefetchFrames(self,paths,dialog=None):
        """Read the frames ``paths`` concurrently into the memory cache on a worker thread
        (lss_core.images.prefetch, #398), so that the loop that follows reads them from memory: on a network
        drive their round trips overlap; on a local disk it stops at the first fast read (one of the first two). Abort in ``dialog``
        (the loading window) or Cancel in the status bar stops it. Returns the number of frames read; never
        raises: a frame it could not read is read, and its error reported, by the caller's own read."""
        from lss_core import images
        if len(paths)<2:
            return 0
        task=progressmod.BackgroundTask(lambda progress: images.prefetch(paths,progress=progress),
                                        label='Reading images',name='lss-prefetch')
        self.waitForTask(task,dialog)
        return task.result if task.error is None else 0

    def placeOverSpecPlot(self,dialog,minimum=(960,760)):
        """Put a working window (Ref Patch) over the top right of the SpecPlot plot, so that the scan list and
        the plot's left part stay in view (#428): REF_PATCH_SHARE of the plot's size and at least ``minimum``,
        its top right at the plot's, kept on the screen."""
        from PyQt5.QtWidgets import QApplication
        from PyQt5.QtCore import QPoint
        host=self.ui.PlotWidget
        top_right=host.mapToGlobal(QPoint(host.width(),0))
        w=max(int(minimum[0]),int(self.REF_PATCH_SHARE[0]*host.width()))
        h=max(int(minimum[1]),int(self.REF_PATCH_SHARE[1]*host.height()))
        screen=QApplication.screenAt(top_right) or QApplication.primaryScreen()
        if screen is not None:
            g=screen.availableGeometry()
            w,h=min(w,g.width()),min(h,g.height())
        dialog.resize(w,h)
        frame=dialog.frameGeometry().width()-dialog.width()     # the title bar and borders, once shown
        x,y=top_right.x()-w-max(frame,0),top_right.y()
        if screen is not None:
            x=max(g.left(),min(x,g.right()-w))
            y=max(g.top(),min(y,g.bottom()-h))
        dialog.move(x,y)
        self.lastRefPatchPlace=(x,y,w,h)

    def placeOverScans(self,dialog):
        """Put a loading window over the selected scans in the scan list, not over the middle of the window
        where the SPEC plot is (the owner, 2026-11-30, #295): its top left at the first selected row in view,
        else at the top of the list, kept on the screen."""
        from PyQt5.QtWidgets import QApplication
        lw=self.ui.scanListWidget
        view=lw.viewport().rect()
        rows=[lw.visualItemRect(it) for it in lw.selectedItems()]
        rows=[r for r in rows if r.intersects(view)]
        corner=min(rows,key=lambda r: r.top()).topLeft() if rows else view.topLeft()
        at=lw.viewport().mapToGlobal(corner)
        dialog.adjustSize()
        screen=QApplication.screenAt(at) or QApplication.primaryScreen()
        if screen is not None:
            g=screen.availableGeometry()
            at.setX(max(g.left(),min(at.x(),g.right()-dialog.width())))
            at.setY(max(g.top(),min(at.y(),g.bottom()-dialog.height())))
        dialog.move(at)
        self.lastProgressPlace=(dialog,at)
        
    def selectAllImages(self):
        if self.ui.imageSelectAllCheckBox.checkState()!=0:
            # self.disconnect(self.ui.imageListWidget,SIGNAL('itemSelectionChanged()'),self.imageSelectedScanChanged)
            self.ui.imageListWidget.itemSelectionChanged.disconnect(self.imageSelectedScanChanged)
            for i in range(self.ui.imageListWidget.count()):
                self.ui.imageListWidget.item(i).setSelected(True)#setItemSelected(self.ui.imageListWidget.item(i),True)
            self.ui.imageListWidget.itemSelectionChanged.connect(self.imageSelectedScanChanged)
            self.imageSelectedScanChanged()
        else:
            self.unSelectedAllImages()
                
    def unSelectedAllImages(self,_index=None):
        """A click on a frame or spectrum (or "Select All" unticked): the box is unticked, and the next scan
        selection ticks it again (#295). The list keeps the selection the click made, as any list does: the one
        frame clicked, or one more or one less with Ctrl. #712: the frames selected before the click were deselected
        here, the clicked frame among them (it was already read and listed as selected), so with the box ticked by
        default the list showed no frame selected while one was read, and Ref Patch reduced that one."""
        box=self.ui.imageSelectAllCheckBox
        if box.checkState()!=0 and self.selectedScanNums and \
                self.specPar[self.selectedScanNums[0]]['Detector'] in ('Pilatus','Vortex'):
            box.setCheckState(0)
        self.ui.gixSumCheckBox.setCheckState(0)


    def imageSelectedScanChanged(self):
        # Clicks in the image list arrive in quick succession when the user
        # drags, shift-clicks or scrolls with the keyboard. Each one used to
        # redraw every selected frame; now a change from the list waits a
        # moment and only the last one is drawn.
        delay=selectionDelayMs()
        if delay>0 and self.sender() is self.ui.imageListWidget:
            if not hasattr(self,'imageSelectionTimer'):
                self.imageSelectionTimer=QTimer(self)
                self.imageSelectionTimer.setSingleShot(True)
                self.imageSelectionTimer.timeout.connect(self.imageSelectionNow)
            self.imageSelectionTimer.start(delay)
            return
        self.imageSelectionNow()

    def flushPendingSelection(self):
        """Process a delayed image-list selection now (used by tests and
        before any action that reads the selection)."""
        timer=getattr(self,'imageSelectionTimer',None)
        if timer is not None and timer.isActive():
            timer.stop()
            self.imageSelectionNow()

    def imageSelectionNow(self):
        if len(self.selectedScanNums)==0:   # no scan selected: nothing to read
            self.refFollowFrames(none=True) # #588: nor a Qz list
            return
        #self.ui.imageSelectAllCheckBox.setCheckState(0)
        self.pilGIDshow=0
        self.pilGISAXSshow=0
        self.ui.statusBar.showMessage('Plotting....Wait!!')
        if  self.specPar[self.selectedScanNums[0]]['Detector']=='Vortex':
            self.mcaSelectedScanChanged()
            self.refFollowFrames(none=True) # #588: no Pilatus frames (self.det stays 'Pilatus'), no Qz list
            self.ui.statusBar.showMessage('Done')
        elif self.specPar[self.selectedScanNums[0]]['Detector']=='Pilatus':
            self.det='Pilatus'
            self.pilSelectedScanChanged()
            self.ui.statusBar.showMessage('Done')
 
        
    def updatePilImageList(self):
        # self.disconnect(self.ui.imageListWidget,SIGNAL('itemSelectionChanged()'),self.imageSelectedScanChanged)
        self.ui.imageListWidget.itemSelectionChanged.disconnect(self.imageSelectedScanChanged)
        self.ui.statusBar.clearMessage()
        self.numFrames={}
        self.pilFileNames=[]
        self.pilFileQzs=[]
        self.pilMonc=np.array([])
        self.pilX=[]
        self.pilY=[]
        self.pil_Dist=[]
        self.pil_PDist=[]
        self.pilAlpha=[]
        self.pilTrueAlpha=[]
        self.pil_Sh=[]
        self.pil_Wavelength=[]
        self.pil_Tth=[]
        self.pil_Chi=[]
        self.pil_Gl2=[]
        self.pil_AbsNum=[]
        self.pil_Phi=[]
        self.pil_Dth=[]
        self.pilX_off=[]
        self.pilY_off=[]
        self.pilFileQxs=[]
        self.pilFileQys=[]
        self.pilScanNum=[]
        self.pilFrameNum=[]
        self.pil_S1v=[]
        self.pil_S1h=[]
        self.pil_S4h=[]
        self.pil_S5h=[]
        self.selectedScanNums.sort()
        for i in self.selectedScanNums:
            #self.ui.scanListWidget.setItemSelected(self.ui.scanListWidget.item(i),True)
            try:
                self.numFrames[i]=len(self.specData[i][self.specData[i]['ScanVar'][0]])  #get frame number for each scan
            except:
                #self.ui.imageListWidget.itemSelectionChanged.connect(self.imageSelectedScanChanged)
                self.messageBox('Warning: scan ' + str(i)+ ' has no data!')
                break
            try:
                scanmonc=self.specData[i]['Monc']
            except KeyError:
                scanmonc=self.specData[i]['monc']
            fname=self.pilScanHead(i)+str(i)+'_'      # the scan's own folder (F17: a 1M scan's in pilatus1m/)
            # frame number -> image file, read from the file name, so that a
            # missing image cannot shift every later frame onto the wrong file
            files={}
            for path in glob.glob(str(fname+'*')):
                try:
                    files[int(path.split('_')[-1].split('.')[0])]=path
                except ValueError:
                    pass
            missing=[]
            for j in range(self.numFrames[i]):
                if j not in files:
                    missing.append(j)
                    continue
                filelist={j:files[j]}
                before={name:len(getattr(self,name)) for name in FRAMELISTS}
                rows=self.ui.imageListWidget.count()
                try:
                    self.pilFileNames.append(filelist[j])
                    fnum=filelist[j].split('_')[-1].split('.')[0].lstrip('0')
                    if fnum=='':
                        fnum='0'
                    absn=self.specPar[i].get('Absorber')
                    model=self.specPar[i].get('DetectorModel')      # F17: the 1M's frames say so
                    self.ui.imageListWidget.addItem('S# '+str(i)+'\tF# '+fnum+'\tQz='+'%.4f'%self.specData[i]['L'][j]+'\tQx='+'%.4f'%self.specData[i]['H'][j]+('\tAbs=?' if absn is None else '\tAbs=%d'%absn)+('\t'+model if model else ''))
                    tagImageItem(self.ui.imageListWidget.item(self.ui.imageListWidget.count()-1),i,int(fnum),'F# '+fnum)
                    self.pilMonc=np.append(self.pilMonc, scanmonc[j])
                    self.pilScanNum.append(i)  
                    self.pilFrameNum.append(j)
                    self.pilFileQzs.append(self.specData[i]['L'][j])
                    self.pilFileQxs.append(self.specData[i]['H'][j])
                    self.pilFileQys.append(self.specData[i]['K'][j])
                    self.pilAlpha.append(np.arcsin(self.pilFileQzs[-1]*self.specPar[i]['Wavelength']/4.0/np.pi))
                    # per frame: the header's In_Rot predates the scan's moves, so a specular scan takes
                    # each frame's from its L (P47, 2026-11-23; lss_core.cuts.true_incidence)
                    self.pilTrueAlpha.append(cuts.true_incidence(self.specData[i],j,self.specPar[i]['Wavelength'],self.specPar[i]['In_Rot']))
                    self.pilX.append(self.specPar[i]['DBPos'][1])
                    self.pil_Wavelength.append(self.specPar[i]['Wavelength'])
                    self.pilY.append(self.specPar[i]['DBPos'][0])
                    self.pil_Dist.append(self.specPar[i]['S2D_Dist'])
                    # the S4 (pinhole) distance; a Pilatus 1M scan's #B5 has none (its 4th field is 0): no pinhole,
                    # so the sample-detector distance (F17, #237; an assumption in OUTPUT_DECISIONS): the core's rule,
                    # lss_core.experiment.pinhole_distance, one for the window and the scripting API
                    self.pil_PDist.append(pinhole_distance(self.specPar[i]))
                    self.pil_Sh.append(self.specPar[i]['Sample_H'])
                    self.pil_S1v.append(self.specPar[i]['S1T']+self.specPar[i]['S1B'])   # top + bottom (was S1T + S1T, defect 10)
                    self.pil_S1h.append(self.specPar[i]['S1L']+self.specPar[i]['S1R'])
                    self.pil_S4h.append(self.specPar[i]['S4L']+self.specPar[i]['S4R'])
                    self.pil_S5h.append(self.specPar[i]['S5L']+self.specPar[i]['S5R'])
                    try:
                        self.pil_Dth.append(self.specData[i]['Det_Th'][j]*np.pi/180.0)
                    except:
                        self.pil_Dth.append(2.0*np.arcsin(np.sqrt(self.pilFileQxs[-1]**2+self.pilFileQys[-1]**2)*self.specPar[i]['Wavelength']/4.0/np.pi))
                    self.pil_Tth.append(self.specPar[i]['Two_Thet'])
                    self.pil_Chi.append(self.specPar[i]['Chi'])
                    self.pil_Gl2.append(self.specPar[i]['g_l2'])
                    self.pil_AbsNum.append(absorber_setting(self.specPar[i]))   # unknown: 0, no factor
                    self.pil_Phi.append(self.specPar[i]['Phi'])
                except Exception:
                    # a frame whose header values cannot be read is left out
                    # entirely, so every per-frame list stays aligned with the image list
                    for name,n in before.items():
                        del getattr(self,name)[n:]
                    self.pilMonc=self.pilMonc[:before['pilFileNames']]
                    while self.ui.imageListWidget.count()>rows:
                        self.ui.imageListWidget.takeItem(self.ui.imageListWidget.count()-1)
                    self.log.exception('scan %s frame %d could not be listed',i,j)
                    missing.append(j)
            if self.specPar[i].get('Absorber') is None and (self.specFileName,i) not in self.absorberUnknownNoted:
                self.absorberUnknownNoted.add((self.specFileName,i))
                self.notify('Scan %d: absorber setting unknown (%s); no absorber factor on its frames, the patch '
                            'scales them as usual.' % (i,'"#A %s"' % self.specPar[i]['AbsorberText']
                                                         if 'AbsorberText' in self.specPar[i] else 'no #A'),
                            title='Absorbers',level='warning')
            if len(missing)>0:
                self.messageBox('Scan '+str(i)+': '+str(len(missing))+' of '+str(self.numFrames[i])+' frames have no readable image ('+listText(missing[:10])+('...' if len(missing)>10 else '')+').')
#            except:
#                self.messageBox('Warning:: #S '+str(i+1)+' has been canceled or no data found.')
        self.pilData={}
        self.pilLogData={}
        self.pilErrorData={}
        self.pilGIOXSData={}
        self.pilGIOXSErrorData={}
        self.pilGIOXSTerms={}       # #607: each GIOXS frame's monitor parts (budget error model; None otherwise)
        self.ui.imageListWidget.itemSelectionChanged.connect(self.imageSelectedScanChanged)

    def pilSelectFrames(self,rows):
        """The selected frames' rows (sorted) and every per-frame list of them (pilSelected*), as read from the frame
        lists; #592: called again with the frames read when a read is stopped, so that nothing refers to a frame
        never read."""
        self.selectedPilFramesNums=np.sort(np.asarray(rows,dtype=int))
        self.selectedPilFrames=[self.ui.imageListWidget.item(int(i)) for i in self.selectedPilFramesNums]
        self.pilSelectedScanNum=[self.pilScanNum[i] for i in self.selectedPilFramesNums]
        self.pilSelectedQzs=[self.pilFileQzs[i] for i in self.selectedPilFramesNums]
        self.pilSelectedMonc=[self.pilMonc[i] for i in self.selectedPilFramesNums]
        self.pilSelectedX=[self.pilX[i] for i in self.selectedPilFramesNums]   #this is the direct beam x pixel
        self.pilSelectedY=[self.pilY[i] for i in self.selectedPilFramesNums]   # this is the direct beam y pixel
        self.pilSelected_Dist=[self.pil_Dist[i] for i in self.selectedPilFramesNums]   # this is the distance btw sample and Pilatus
        self.pilSelected_PDist=[self.pil_PDist[i] for i in self.selectedPilFramesNums] # this is the distance between the two slits before the detector. Useful only for pinhole kind of setup
        self.pilSelected_Sh=[-self.pil_Gl2[i]*np.tan(self.pilAlpha[i]) for i in self.selectedPilFramesNums]
        self.pilSelected_Alpha=[self.pilAlpha[i] for i in self.selectedPilFramesNums]
        self.pilSelected_TrueAlpha=[self.pilTrueAlpha[i] for i in self.selectedPilFramesNums]
        self.pilSelected_Wavelength=[self.pil_Wavelength[i] for i in self.selectedPilFramesNums]
        self.pilSelected_Dth=[self.pil_Dth[i] for i in self.selectedPilFramesNums]
        self.pilSelected_Tth=[self.pil_Tth[i] for i in self.selectedPilFramesNums]
        self.pilSelected_Chi=[self.pil_Chi[i] for i in self.selectedPilFramesNums]
        self.pilSelected_Gl2=[self.pil_Gl2[i] for i in self.selectedPilFramesNums]
        self.pilSelected_AbsNum=[self.pil_AbsNum[i] for i in self.selectedPilFramesNums]
        self.pilSelected_Phi=[self.pil_Phi[i] for i in self.selectedPilFramesNums]

    def pilKeepFramesRead(self,read):
        """#592: a read stopped (Cancel) before the last selected frame: only the frames read stay selected (the
        image list changed without its handler) and their lists kept, so that the tabs draw only frames read."""
        total=len(self.selectedPilFramesNums)
        lst=self.ui.imageListWidget
        lst.blockSignals(True)
        try:
            for i in self.selectedPilFramesNums:
                if i not in read:
                    item=lst.item(int(i))
                    if item is not None:
                        item.setSelected(False)
        finally:
            lst.blockSignals(False)
        box=self.ui.imageSelectAllCheckBox          # not all frames are selected any more
        box.blockSignals(True)
        box.setCheckState(0)
        box.blockSignals(False)
        self.pilSelectFrames(read)
        self.notify('Reading the frames was stopped: %d of the %d selected were read, and only those stay selected.'
                    %(len(read),total),title='Pilatus',level='info')

    def pilSelectedScanChanged(self):
        self.pilmovieindex=0
        self.pilMovieIndex=0             # a new selection: its movie starts at its first frame (F69)
        self.pilMovieForce=False
        if hasattr(self,'pilMovieTimer'):
            self.pilMovieTimer.stop()
        #        self.disconnect=(self.ui.gidComboBox, SIGNAL('currentIndexChanged(int)'), self.pilGID)
#        self.ui.gidComboBox.setCurrentIndex(0)
#        self.connect=(self.ui.gidComboBox, SIGNAL('currentIndexChanged(int)'), self.pilGID)
        bad_pix = int(self.ui.pilBPCiteSpinBox.value())
        bad_fac = int(self.ui.pilBPCfacSpinBox.value())
        self.ui.statusBar.clearMessage()
        self.pilSelectFrames([self.ui.imageListWidget.row(it) for it in self.ui.imageListWidget.selectedItems()])
        fac=float(self.ui.bgFacLineEdit.text())
        j=0
        self.progressDialog=QProgressDialog('Reading Pilatus Images','Abort',0,100)
        self.placeOverScans(self.progressDialog)
        self.progressDialog.setWindowModality(Qt.WindowModal)
        self.progressDialog.setWindowTitle('Wait')
        self.progressDialog.setAutoClose(True)
        self.progressDialog.setAutoReset(True)
        self.progressDialog.setMinimum(1)
        self.progressDialog.setMaximum(len(self.selectedPilFramesNums))
        self.progressDialog.show()
        self.prefetchFrames([self.pilFileNames[i] for i in self.selectedPilFramesNums],self.progressDialog)
        pilProg=self.startProgress('Reading Pilatus images',len(self.selectedPilFramesNums))
        self.pilbadpixLoc = {}
        self.pilSaturated = {}      # frame -> its full counters (pilatus3, #388), when camserver's errors apply
        self.pilTiers = {}          # frame -> its pixel tiers (pilatus3.mask_tiers, #391), likewise
        self.pilSigmaRate = {}      # frame -> its rate-correction error per pixel (pilatus3, #388), likewise
        self.pilMonitorTerms = {}   # budget error model: monitor parts of background-subtracted frames
        self.pilBgScale = {}        # frame -> how its background-subtracted copy was normalised (#466, gidFrames)
        read=[]                     # #592: the frames this read reached
        for i in self.selectedPilFramesNums:
            if len(self.ui.backgroundListWidget.selectedItems())==0:
                self.pilatus.openFile(self.pilFileNames[i],bad_pix=bad_pix,bad_fac=bad_fac)
                self.pilData[i]=self.pilatus.imageData
                self.pilLogData[i]=np.log10(self.pilData[i]+1)
                self.pilErrorData[i]=self.pilatus.errorData
                self.xyzformat='x=%.3f,y=%.3f,z=%.2e'
                self.pilbadpixLoc[i] = self.pilatus.imbadPix
                if self.pilatus.pixelErrors is not None:
                    self.pilSaturated[i]=self.pilatus.pixelErrors.saturated
                    self.pilSigmaRate[i]=self.pilatus.pixelErrors.sigma_rate
                self.pilTiers[i]=self.pilatus.pixelTiers
            else:
                self.pilatus.openFile(self.pilFileNames[i],bad_pix=bad_pix,bad_fac=bad_fac)
                self.pilData[i]=self.pilatus.imageData
                self.pilErrorData[i]=self.pilatus.errorData
                if self.pilatus.pixelErrors is not None:
                    self.pilSaturated[i]=self.pilatus.pixelErrors.saturated
                    self.pilSigmaRate[i]=self.pilatus.pixelErrors.sigma_rate
                self.pilTiers[i]=self.pilatus.pixelTiers
                gains=self.pilGains([self.pilSelectedScanNum[j]])
                self.pilatus.sumFiles({i:self.pilData[i]},{i:self.pilErrorData[i]},absfac=self.absfac,absnum=[self.pilSelected_AbsNum[j]],mon=[self.pilSelectedMonc[j]],gain=gains) # For the Normalization Calculation Only!!
                # #466: the GID patch bins raw counts; it rebuilds them from the normalised copy below and
                # subtracts the background in them (gidFrames), so it keeps what was used here, not another copy
                self.pilBgScale[i]=dict(monitor=float(self.pilSelectedMonc[j]),absfac=self.absfac,
                                        absnum=self.pilSelected_AbsNum[j],gain=1.0 if gains is None else float(gains[0]),
                                        model=self.pilatus.errors,fac=fac,bg=self.bgData,bg_error=self.bgError)
                self.pilGIOXSData[i]=self.pilatus.imageData   #for GIOXS data, bg substraction has to be done in 1D format. So keep it without bg image substraction
                self.pilGIOXSErrorData[i]=self.pilatus.errorData
                terms=None
                self.pilGIOXSTerms[i]=None
                if self.errorModel.budget:
                    terms=MonitorTerms()
                    terms.extend(self.pilatus.monitorTerms)
                    self.pilGIOXSTerms[i]=MonitorTerms()     # #607: before the background takes its part
                    self.pilGIOXSTerms[i].extend(self.pilatus.monitorTerms)
                # frame - fac x B, its variance, B's monitor terms at -fac and the clamp: one implementation with
                # Experiment.cut(background=...) (lss_core.normalise.subtract_background)
                self.pilData[i],self.pilErrorData[i],terms=normalise.subtract_background(
                    self.pilatus.imageData,self.pilatus.errorData,self.bgData,self.bgError,fac,
                    self.ui.bgIgnoreNegCheckBox.checkState()!=0,terms,getattr(self,'bgMonitorTerms',MonitorTerms()))
                if terms is not None:
                    self.pilMonitorTerms[i]=terms
                self.pilLogData[i]=np.log10(np.where(self.pilData[i]<=0,1e-10,self.pilData[i]))
                j=j+1
                self.xyzformat='x=%.3f,y=%.3f,z=%.2e'
            read.append(i)
            self.progressDialog.setLabelText('Reading Pilatus Frame #'+str(i))     
            self.updateProgress()
            if self.stepProgress(pilProg,text='frame #'+str(i)) or self.progressDialog.wasCanceled()==True:
                break
        self.progressDialog.close()
        self.finishProgress(pilProg)
        if len(read)<len(self.selectedPilFramesNums):
            self.pilKeepFramesRead(read)
        self.pilFrameNumsWithSameQz={}
        self.pilFrameAbsWithSameQz={} 
        for i in self.selectedPilFramesNums:
            if float(format(self.pilFileQzs[i],'.4f')) in self.pilFrameNumsWithSameQz:                
                self.pilFrameNumsWithSameQz[float(format(self.pilFileQzs[i],'.4f'))].append(i)
                self.pilFrameAbsWithSameQz[float(format(self.pilFileQzs[i],'.4f'))].append(self.pil_AbsNum[i])
            else:
                self.pilFrameNumsWithSameQz[float(format(self.pilFileQzs[i],'.4f'))]=[i]
                self.pilFrameAbsWithSameQz[float(format(self.pilFileQzs[i],'.4f'))]=[self.pil_AbsNum[i]]
        try:
            self.refFollowFrames()      # #588: the Reflectivity tab's Qz list follows the frames, no button
        except Exception:
            self.log.exception('The Qz list from the selected frames')
        # the range of what is drawn (imageMax/imageMin, per Monc, owner 2026-11-23) and the colour
        # limits are set by the redraw (pilDrawFrames); here the kind of frame and its log default
        self.pilSetKind()
#        try:
        self.pilShowTab()               # #427: only where the selection's kind wants the Pilatus tab
        self.updatePilPlotData()
        self.pilMoviePending=False
        if self.pilMovieOn():            # 5 or more frames: the movie plays (owner Q7, 2026-12-06) once its tab is on show (#427)
            if self.ui.PlotWidget.currentWidget() is self.ui.pilatusTab:
                self.pilMoviePlay(True)
            else:
                self.pilMoviePending=True
        if self.pilKind=='burn-gid':     # #302: a static-angle GID burn opens the GID tab, its frames and fits
            try:
                self.showGidBurn()
            except Exception:
                self.log.exception('GID tab')
            else:                        # #431: and its burn test starts by itself, once this selection is done
                st=getattr(self,'gidBurnState',{}) or {}
                if st.get('scan') is not None:
                    QTimer.singleShot(0,lambda s=st['scan']:self.gidAutoBurn(s))
        elif self.pilKind=='gid':        # #303: a GID series is patched in the background, ready for GID Patch
            try:
                self.gidBackgroundStart()
            except Exception:
                self.log.exception('GID patch in the background')
#        except:
#            self.messageBox('Warning:: Some scans maybe missing')
            
    def updatePilMaxSlider(self):
        self.pilSliderTimer.stop()
        log=self.ui.pilLogIntCheckBox.checkState()!=0
        v=display.slider_value(self.ui.pilMaxHorizontalSlider.value(),self.imageMin,self.imageMax,log)
        self.ui.pilMaxLineEdit.setText('%.6g' % v)
        self.ui.pilMinHorizontalSlider.setMaximum(max(display.slider_position(v,self.imageMin,self.imageMax,log),0))
        self.pilLimitsTyped()

    def updatePilMinSlider(self):
        # the slider runs from imageMin to imageMax, evenly in log10 on a log scale (before
        # 2026-11-23: slider x (max - min) / 100, without min; lss_core.display.slider_value)
        self.pilSliderTimer.stop()
        log=self.ui.pilLogIntCheckBox.checkState()!=0
        v=display.slider_value(self.ui.pilMinHorizontalSlider.value(),self.imageMin,self.imageMax,log)
        self.ui.pilMinLineEdit.setText('%.6g' % v)
        self.pilLimitsTyped()

    def addBGImagestoList(self):
        if self.det is None or len(self.ui.imageListWidget.selectedItems())==0:
            self.messageBox('Please select the background images in the image list first!')
            return
        self.ui.backgroundListWidget.clear()
        for item in self.ui.imageListWidget.selectedItems():
            self.ui.backgroundListWidget.addItem(item.clone())   # the text and the item data
        self.bgpilData={}
        self.bgpilErrorData={}
        self.bgMonc={}
        self.bgAbsNum={}
        self.bgScanNum={}
        # row -> (scan, point) of the frame (#469: a GID map's recipe names them), for frames of this SPEC file read
        # as counts. Clearing the list above drops its selection, so frames read with a background on are read again
        # as counts first (bgSelectionChanged); a frame still holding a background-subtracted copy is not named
        self.bgPoints={}
        self.bgSpec=getattr(self,'specFileName',None)
        named=not any(i in getattr(self,'pilBgScale',{}) for i in self.selectedPilFramesNums)
        j=0
        if self.det=='Pilatus':
            for i in self.selectedPilFramesNums:
                if named:
                    self.bgPoints[j]=(int(self.pilScanNum[i]),int(self.pilFrameNum[i]))
                self.bgpilData[j]=self.pilData[i]
                self.bgpilErrorData[j]=self.pilErrorData[i]
                self.bgMonc[j]=self.pilSelectedMonc[j]
                self.bgAbsNum[j]=self.pilSelected_AbsNum[j]
                self.bgScanNum[j]=self.pilSelectedScanNum[j]
                j=j+1
            
    def bgSelectAll(self):
        try:
            self.ui.backgroundListWidget.itemSelectionChanged.disconnect(self.bgSelectionChanged)
        except:
            pass
        #self.disconnect(self.ui.backgroundListWidget, SIGNAL('itemSelectionChanged()'),self.bgSelectionChanged)
        if self.ui.bgSelectAllCheckBox.checkState()!=0:
            for i in range(self.ui.backgroundListWidget.count()):
                self.ui.backgroundListWidget.item(i).setSelected(True)#.setItemSelected(self.ui.backgroundListWidget.item(i),True)
        else:
            for i in range(self.ui.backgroundListWidget.count()):
                self.ui.backgroundListWidget.item(i).setSelected(False)#setItemSelected(self.ui.backgroundListWidget.item(i),False)
        self.ui.backgroundListWidget.itemSelectionChanged.connect(self.bgSelectionChanged)
        self.bgSelectionChanged()
        
            
    def bgSelectionChanged(self):
        if self.det is None:   # no images loaded: nothing to select from
            return
        self.selectedBgFrameNums=[self.ui.backgroundListWidget.row(item) for item in self.ui.backgroundListWidget.selectedItems()]
        #print self.selectedBgFrameNums
        self.selectedBgData={}
        self.selectedBgError={}
        self.selectedBgAbsNum=[]
        self.selectedBgScanNum=[]
        self.selectedBgMonc=[]
        
        if self.det=='Pilatus':
            for i in self.selectedBgFrameNums:
                self.selectedBgData[i]=self.bgpilData[i]
                self.selectedBgError[i]=self.bgpilErrorData[i]
                self.selectedBgMonc.append(self.bgMonc[i])
                self.selectedBgAbsNum.append(self.bgAbsNum[i])
                self.selectedBgScanNum.append(self.bgScanNum[i])
            if len(self.selectedBgFrameNums)>0:   # nothing selected: no background to form
                self.noteMixedAbsorbers(self.selectedBgAbsNum,'The background image')
                self.pilatus.sumFiles(self.selectedBgData,self.selectedBgError,absfac=self.absfac,absnum=self.selectedBgAbsNum,mon=self.selectedBgMonc,tag='bg',gain=self.pilGains(self.selectedBgScanNum))
                self.bgData=self.pilatus.imageData
                self.bgError=self.pilatus.errorData
                self.bgMonitorTerms=self.pilatus.monitorTerms
        if self.det=='Pilatus' and len(self.selectedPilFramesNums)>0:
            self.pilSelectedScanChanged()
#        if len(self.ui.backgroundListWidget.selectedItems())>0:
#            self.ui.gixSumCheckBox.setCheckState(2)
        
        
    BG_ROW_RECORDS=('bgpilData','bgpilErrorData','bgMonc','bgAbsNum','bgScanNum',
                    'bgPoints')   # the Background list's records, keyed by row (addBGImagestoList)

    def removeBGImages(self):
        """Take the selected rows out of the Background list (#470). The per-row records (BG_ROW_RECORDS) follow
        their rows to the new row numbers (bgPoints keeps only the rows it named), and the frames on show are
        read again with what is still selected, as counts when nothing is. Before, the removed frame stayed
        subtracted until the scans were selected again, and each remaining row used the frame of its old row."""
        lw=self.ui.backgroundListWidget
        gone={lw.row(item) for item in lw.selectedItems()}
        if not gone:
            return
        n=lw.count()
        lw.itemSelectionChanged.disconnect(self.bgSelectionChanged)
        for row in sorted(gone,reverse=True):
            lw.takeItem(row)
        kept=[r for r in range(n) if r not in gone]
        for name in self.BG_ROW_RECORDS:
            old=getattr(self,name,None)
            if isinstance(old,dict):
                setattr(self,name,{new:old[r] for new,r in enumerate(kept) if r in old})
        lw.itemSelectionChanged.connect(self.bgSelectionChanged)
        box=self.ui.bgSelectAllCheckBox
        box.blockSignals(True)     # its bgSelectAll would read the frames again too: once is enough, below
        box.setCheckState(0)
        box.blockSignals(False)
        self.bgSelectionChanged()

    def update2dPlots(self):
        if getattr(self,'det',None) is None:   # no frames selected yet: nothing to redraw
            return
        if self.det=='Pilatus':
            self.updatePilPlotData()

            
    def typedPilGeometry(self):
        """(distance, x centre, y centre) per selected frame from the typed
        fields (SPEC box unticked), or None after one message when they do
        not read as numbers: an empty field raised ValueError (found by the
        sweep's random walk, 2026-11-23). The callers then use the SPEC
        values for that redraw; the fields are left as typed."""
        try:
            d=float(self.ui.pilSDDistLineEdit.text())
            t=self.ui.pilDBPosLineEdit.text().split(',')
            x,y=float(t[0]),float(t[-1])
        except (ValueError,IndexError):
            self.notify('Distance or direct-beam position is not a number: the SPEC values are used.')
            return None
        one=np.ones_like(self.selectedPilFramesNums)
        return d*one,x*one,y*one

    def updatePilPlotData(self):
        if self.pilGIDshow==0 and self.pilGISAXSshow==0 and len(self.selectedPilFramesNums)!=0:
            self.pilDrawFrames()
        elif self.pilGIDshow!=0 and len(self.selectedPilFramesNums)!=0:
            self.pilGIDPlot()
        elif self.pilGISAXSshow!=0 and len(self.selectedPilFramesNums)!=0:
            self.showPilGISAXS()

    # ---- the Pilatus frames display (F69, F70, F88; lss_core.display) ----
    # Owner, 2026-11-23 (docs/gui/questions.md): display settings and zoom do not change between
    # redraws, scans or sessions and reset only on a new SPEC file (Q9); log for scattering frames,
    # linear for direct beam and dark, the top at the 99.999th percentile with the direct beam masked
    # (Q8 had the 99.9th; 100x higher on reflectivity frames since 2026-11-30, #300); one shared scale on per-Monc, absorber-corrected values (Q-IMG-4); nearest pixels and
    # viridis (Q-IMG-8, 14). The frames are drawn by the image panel (views.image, pyqtgraph, #465): its tiles,
    # and so the zoom, survive every redraw.

    def initPilDisplay(self):
        from PyQt5.QtWidgets import QPushButton, QLabel, QSizePolicy
        self.pilMode=None                 # 'movie', 'tiles' or 'sum' once frames are drawn (pilDrawFrames)
        self.pilShown=[]                  # positions in the selection of the frames drawn
        self.pilDispCache=(None,{})
        self.pilLimitsCache=(None,None)
        self.pilKind='other'
        self.pilBuildViewHost()
        cursor=QLabel('',self.ui.pilViewHost)
        cursor.setObjectName('pilCursorLabel')
        addendumtip.tip(cursor,'The point under the cursor and the value of the frame or map there.','pilatus.cursor')
        cursor.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        cursor.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.ui.pilCursorLabel=cursor
        self.pilFrames.cursor.connect(self.pilCursorMoved)
        self.pilFrames.view_changed.connect(self.pilViewMoved)
        self.pilGisaxs.cursor.connect(self.pilCursorMoved)       # GISAXS: the same readout; its zoom is not kept
        self.pilGid.panel.cursor.connect(self.pilCursorMoved)    # the GID map: the same readout (#465 plan 2)
        for name,text,slot,tip,key in (
                ('pilHomePushButton','Home',self.pilHome,
                 'Back to the remembered zoom of the frame (the whole map on the GID map and GISAXS).','pilatus.home'),
                ('pilFitAllPushButton','Fit all',self.pilFitAll,
                 'Show the whole frame (on the GID map and GISAXS, the whole map).','pilatus.fit-all'),
                ('pilSaveImagePushButton','Save image…',self.pilSaveImage,
                 'Save the view shown as a PNG, PDF or SVG picture.','pilatus.save-image'),
                ):
            b=QPushButton(text,self.ui.pilViewHost)
            b.setObjectName(name)
            addendumtip.tip(b,tip,key)
            b.clicked.connect(slot)
            self.ui.pilViewButtons.addWidget(b)
            setattr(self.ui,name,b)
        self.ui.pilViewButtons.addWidget(cursor,1)
        # the colour scale's buttons beside its limits, apart from the view's (the owner, 2026-11-30, #300)
        row=self.ui.horizontalLayout_28
        for name,text,slot,tip,key in (
                ('pilAutoScalePushButton','Auto scale',self.pilAutoScale,
                 'Go back to the automatic colour limits for this kind of frame.','pilatus.auto-scale'),
                ('pilFullScalePushButton','Full scale',self.pilFullScale,
                 'Set the colour scale to the whole range of the selected frames.','pilatus.full-scale')):
            b=QPushButton(text,self)
            b.setObjectName(name)
            addendumtip.tip(b,tip,key)
            b.clicked.connect(slot)
            row.addWidget(b)
            setattr(self.ui,name,b)
        # the sliders redraw the image while they move (#300: 65 ms for the colour limits alone against
        # 120-180 ms for a whole redraw, measured on NX frames); the limits are kept when they are released
        self.pilSliderTimer=QTimer(self)
        self.pilSliderTimer.setSingleShot(True)
        self.pilSliderTimer.setInterval(30)
        self.pilSliderTimer.timeout.connect(self.pilSlidersLive)
        for s in (self.ui.pilMinHorizontalSlider,self.ui.pilMaxHorizontalSlider):
            s.sliderMoved.connect(lambda _v: self.pilSliderTimer.start())
            low=s is self.ui.pilMinHorizontalSlider
            addendumtip.tip(s,'Drag to set the %s of the colour scale.' % ('bottom' if low else 'top'),
                            'pilatus.min-slider' if low else 'pilatus.max-slider')
        for e in (self.ui.pilMinLineEdit,self.ui.pilMaxLineEdit):
            e.returnPressed.disconnect(self.update2dPlots)
            e.returnPressed.connect(self.pilLimitsTyped)
        self.ui.pilLogIntCheckBox.stateChanged.connect(self.pilRememberDisplay)
        for box in (self.ui.pilCMapComboBox,self.ui.pilAspectComboBox,self.ui.pilAxesComboBox):
            box.currentIndexChanged.connect(self.pilRememberDisplay)
        # #300 (the owner, 2026-11-30): a real-space choice, last: pixels times the pixel size
        self.ui.pilAxesComboBox.addItem(self.REAL_AXES)
        addendumtip.tip(self.ui.pilAxesComboBox,'The frames\' axes: pixels, angles, Q, or millimetres on the detector.',
                        'pilatus.axes')
        addendumtip.tip(self.ui.pilLogIntCheckBox,'Log scale for the frames; the default depends on the kind of frame.',
                        'pilatus.log-int')
        addendumtip.tip(self.ui.pilCMapComboBox,'The colour map of the frames; viridis by default.','pilatus.colour-map')
        self.ui.pilAspectComboBox.setToolTip(
            'equal: a unit as long on both axes. The frames widen one axis for it (#465); '
            'the GID map and GISAXS shrink the box')
        for e,end,key in ((self.ui.pilMinLineEdit,'bottom','pilatus.min'),(self.ui.pilMaxLineEdit,'top','pilatus.max')):
            addendumtip.tip(e,'The %s of the colour scale; type a value and press Enter.' % end,key)
        self.pilDisplay=dict(self.prefs.get('pil_display') or {})
        self.pilApplyDisplay()

    REAL_AXES=display.REAL_AXES      # the Axes box's real-space choice: one literal, display's (extent_for)

    def pilShowPage(self,widget):
        """Turn the Pilatus stack to ``widget`` (the GISAXS panel, the GID result's page, the wait label, the empty
        start-up page). A wheel zoom of the frames not reported yet is remembered first, as every page that hides
        them must (#465)."""
        self.pilFrames.flush_report()
        self.ui.pilStack.setCurrentWidget(widget)

    def pilApplyDisplay(self):
        """The remembered colour map, aspect and Axes into their boxes (no redraw)."""
        d=self.pilDisplay
        for box,key,default in ((self.ui.pilCMapComboBox,'cmap',display.DEFAULT_CMAP),
                                (self.ui.pilAspectComboBox,'aspect','auto'),
                                (self.ui.pilAxesComboBox,'axes','Pixels')):
            k=box.findText(str(d.get(key,default)))
            if k<0:
                k=max(box.findText(default),0)
            box.blockSignals(True)
            box.setCurrentIndex(k)
            box.blockSignals(False)

    def pilSaveDisplay(self):
        import json
        self.setPreference('pil_display',json.loads(json.dumps(self.pilDisplay)))

    def pilDisplayForFile(self,fname):
        """A new SPEC file resets the display (Q9); the same file again keeps it."""
        spec=os.path.abspath(fname)
        if self.pilDisplay.get('spec')!=spec:
            self.pilDisplay={'spec':spec}
            self.pilMode=None
            self.pilApplyDisplay()
            if hasattr(self.ui,'pilViewComboBox'):
                self.pilApplyMovieSettings()
            if hasattr(self.ui,'pilRoiLogCheckBox'):
                self.roiApplySettings()
            self.pilSaveDisplay()

    def pilRememberDisplay(self,*args):
        if self.sender() is self.ui.pilLogIntCheckBox:
            self.pilDisplay.setdefault('log',{})[self.pilKind]=self.ui.pilLogIntCheckBox.checkState()!=0
        else:
            self.pilDisplay['cmap']=str(self.ui.pilCMapComboBox.currentText())
            self.pilDisplay['aspect']=str(self.ui.pilAspectComboBox.currentText())
            self.pilDisplay['axes']=str(self.ui.pilAxesComboBox.currentText())
        self.pilSaveDisplay()

    def scanSeriesKind(self,n):
        """The kind of the series scan ``n`` belongs to (lss_core.series), or None."""
        for s in getattr(self,'seriesAll',None) or []:
            if n in s.scans.values():
                return s.kind
            for m,r in s.aux:
                if m==n:
                    return seriesmod.aux_kind(r,s.kind)
        return None

    SCAN_FITS_KEPT=32               # #410: shape fits kept, by their data and options

    def scanShapeFitApplies(self,n):
        """Whether the scan plot fits scan ``n``'s shape (#410; the owner, 2026-12-03: "The scan shape fit is for
        sh scans and possibly other alignment scans (slits) ... We should only use it where it's applicable"):
        an alignment scan of a series (lss_core.series.ALIGN_ROLES), an sh scan, or a scan of one motor over a
        range that belongs to no series (slits and the like). A data scan (reflectivity, GID, XFNTR, an energy
        scan, a burn, any scan of a data series) and a scan whose motor does not move are not fitted."""
        kind=self.scanSeriesKind(n)
        if kind is not None:
            return kind=='alignment'
        command=' '.join(str(self.specData.get(n,{}).get('ScanLine','')).split()[2:])
        if seriesmod.is_sh_scan(command):
            return True
        words=command.split()
        if len(words)<4 or words[0] not in ('ascan','dscan','lup'):
            return False
        try:
            return float(words[2])!=float(words[3])
        except ValueError:
            return False

    def scanShapeFit(self,x,y,sigma,kw):
        """peaks.fit_scan(x, y, sigma, **kw), kept for a repeat selection of the same scan (#410): the same data
        and options give the same fit, so it is made once (identical numbers)."""
        def key(a):
            a=None if a is None else np.asarray(a)
            return None if a is None else (a.dtype.str,a.shape,a.tobytes())
        k=(key(x),key(y),key(sigma),tuple(sorted(kw.items())))
        kept=getattr(self,'_scanFits',None)
        if kept is None:
            kept=self._scanFits={}
        if k not in kept:
            if len(kept)>=self.SCAN_FITS_KEPT:
                kept.clear()
            kept[k]=peaks.fit_scan(x,y,sigma,**kw)
        return kept[k]

    def pilFrameKind(self,i):
        """Display kind of frame ``i`` (lss_core.display.kind_of)."""
        try:
            return display.kind_of(self.scanSeriesKind(self.pilScanNum[i]),np.degrees(self.pil_Dth[i]),
                                   self.pilMonc[i],self.pilFileQzs[i])
        except (IndexError,TypeError,ValueError):
            return 'other'

    def pilSetKind(self):
        """The kind of the selection (its first frame) and its remembered or default log scale."""
        frames=self.selectedPilFramesNums
        self.pilKind=self.pilFrameKind(frames[0]) if len(frames) else 'other'
        log=bool(self.pilDisplay.get('log',{}).get(self.pilKind,display.default_log(self.pilKind)))
        box=self.ui.pilLogIntCheckBox
        box.blockSignals(True)
        box.setChecked(log)
        box.blockSignals(False)

    def pilDisplayData(self,frames):
        """{frame: its values per Monc, absorber and gain} (pilFrameNormalised), kept while
        nothing they depend on changes."""
        bg=len(self.ui.backgroundListWidget.selectedItems())!=0
        try:
            gains=repr(self.pilGains(sorted(set(self.pilScanNum[i] for i in frames))))
        except Exception:
            gains=''
        key=(tuple((i,id(self.pilData.get(i))) for i in frames),repr(self.absfac),bg,
             id(getattr(self,'bgData',None)),gains,repr(getattr(self,'errorModel',None)))
        if self.pilDispCache[0]!=key:
            self.pilDispCache=(key,{i:self.pilFrameNormalised(i)[0] for i in frames})
            self.pilLimitsCache=(None,None)
        return self.pilDispCache[1]

    def pilSetRange(self,arrays):
        """imageMax/imageMin (the ends of the sliders) from the normalised frames shown."""
        try:
            self.imageMax=max(float(np.max(a)) for a in arrays)
            if not self.imageMax>0:
                self.imageMax=1
            pos=[a[a>0] for a in arrays]
            pos=[p for p in pos if p.size]
            self.imageMin=min(float(np.min(p)) for p in pos) if pos else self.imageMax/1000.0
        except Exception:
            self.imageMax=100
            self.imageMin=0

    def pilBeamMask(self,j,shape):
        """Mask of the direct beam on the frame at position ``j`` of the selection (none on direct-beam
        and dark frames, whose beam is the point)."""
        if self.pilKind in ('direct','dark'):
            return None
        try:
            row,col=display.direct_beam_pixel(float(self.xcenter[j]),float(self.ycenter[j]),float(self.alpha[j]),
                                              float(self.truealpha[j]),float(self.dth[j]),
                                              float(self._pilDistance0[j]))
        except (IndexError,TypeError,ValueError):
            return None
        return display.beam_mask(shape,row,col)

    def pilAutoLimits(self,frames,disp,log):
        key=(self.pilDispCache[0],log,self.pilKind,tuple(np.round(np.asarray(self.xcenter,float),3)),
             tuple(np.round(np.asarray(self.ycenter,float),3)))
        if self.pilLimitsCache[0]!=key:
            arrays=[disp[i] for i in frames]
            masks=[self.pilBeamMask(j,a.shape) for j,a in enumerate(arrays)]
            self.pilLimitsCache=(key,display.robust_limits(arrays,log,masks,top=display.FRAME_TOP_PERCENTILE))
        return self.pilLimitsCache[1]

    def pilGeometry(self):
        """Direct-beam pixel and distance of each selected frame: from SPEC, or typed."""
        pilXMax=float(self.pilatus.NCOLS)*np.ones_like(self.selectedPilFramesNums)-1
        self.wavelength=np.array(self.pilSelected_Wavelength)
        self.alpha=np.array(self.pilSelected_Alpha)
        self.truealpha=np.array(self.pilSelected_TrueAlpha)
        self.dth=np.array(self.pilSelected_Dth)
        if self.ui.pilSpecCheckBox.checkState()!=0: #if this CB is checked, use spec value
            if self.checkSameArrays(self.pilSelectedX)==False or self.checkSameArrays(self.pilSelectedY)==False or self.checkSameArrays(self.pilSelected_Dist)==False:
                self.messageBox('Warning:: The selected frames have different Pilatus parameters; the parameters of the first frames are used here!!')
            try:
                self.ui.pilSDDistLineEdit.setText(str(self.pilSelected_Dist[0]))
                self.ui.pilDBPosLineEdit.setText(str(int(pilXMax[0])-self.pilSelectedX[0])+','+str(self.pilSelectedY[0]))
                self.distance=np.array(self.pilSelected_Dist)
                self.xcenter=np.array(pilXMax[0]-self.pilSelectedX) # image was flipped from left to right, i.e., x=194
                self.ycenter=np.array(self.pilSelectedY)
            except:
                pass
        else:   #if this CB is unchecked, use input value
            typed=self.typedPilGeometry()
            if typed is not None:
                self.distance,self.xcenter,self.ycenter=typed
            else:                                       # the SPEC values, as with the box ticked
                self.distance=np.array(self.pilSelected_Dist)
                self.xcenter=np.array(pilXMax[0]-self.pilSelectedX)
                self.ycenter=np.array(self.pilSelectedY)
        self._pilDistance0=np.array(self.distance,dtype=float)

    def pilFrameGeometry(self):
        """The selected frames' geometry as pilGeometry left it (display.FrameGeometry, #465)."""
        return display.FrameGeometry(n=len(self.selectedPilFramesNums),ncols=self.pilatus.NCOLS,
                                     nrows=self.pilatus.NROWS,pixel_mm=self.pilatus.pix_size,
                                     wavelength=self.wavelength,alpha=self.alpha,truealpha=self.truealpha,
                                     dth=self.dth,distance=self._pilDistance0,
                                     pinhole_distance=getattr(self,'pilSelected_PDist',None),
                                     xcenter=self.xcenter,ycenter=self.ycenter,
                                     pinhole=self.ui.pilPinholeCheckBox.checkState()!=0)

    def pilExtents(self,axes):
        """Extent of every selected frame in the Axes choice ``axes``: display.FrameExtent (x0, x1, y0, y1,
        detector-arm column, x label, y label, distance; #465 moved the arithmetic to display.extent_for). Sets
        self.distance as the redraw always did (the pinhole distance for frames above Det_Th 1 deg in Angles
        and Q)."""
        e=display.extent_for(self.pilFrameGeometry(),axes)
        self.distance=e.distance
        return e

    def pilLimits(self,frames,disp,log):
        """(vmin, vmax): typed for this kind of frame, else automatic (lss_core.display)."""
        locked=self.pilDisplay.get('limits',{}).get(self.pilKind)
        if locked:
            return display.safe_limits(locked[0],locked[1],log)
        return self.pilAutoLimits(frames,disp,log)

    def pilShowLimits(self,vmin,vmax,log):
        """The limits in the Min and Max fields and sliders, without redrawing."""
        self.ui.pilMinLineEdit.setText('%.6g' % vmin)
        self.ui.pilMaxLineEdit.setText('%.6g' % vmax)
        for s,v in ((self.ui.pilMinHorizontalSlider,vmin),(self.ui.pilMaxHorizontalSlider,vmax)):
            s.blockSignals(True)
            s.setRange(0,100)
            s.setValue(display.slider_position(v,self.imageMin,self.imageMax,log))
            s.blockSignals(False)

    def pilViewChoice(self):
        """'movie' or 'tiles' for 5 or more frames (3 or 4 are tiled), and the number of tiles (pilViewComboBox)."""
        if getattr(self,'pilMovieForce',False):
            return 'movie',display.MAX_TILES
        view=self.pilDisplay.get('view','movie')
        if view in ('tiles4','tiles6'):
            return 'tiles',int(view[-1])
        return 'movie',display.MAX_TILES

    def pilTitle(self,i):
        try:
            n=self.pilScanNum[i]
            model=(self.specPar.get(n,{}) or {}).get('DetectorModel')      # F17: say when it is the 1M
            return 'S# %d pt %d%s' % (n,self.pilFrameNum[i],' · %s' % model if model else '')
        except (IndexError,TypeError):
            return 'F #%s' % i

    # ---- F17 (#237): each scan's image folder: pilatus/ for the 100K, the folder its header names (#B5: pilatus1m/)

    def pilFolderName(self,scan):
        return (self.specPar.get(scan,{}) or {}).get('ImageFolder') or self.pilDirName

    def resolvePilatusFolders(self,scans):
        """Find the image folder of each Pilatus scan among ``scans`` beside the SPEC file; one that is missing
        is asked for once (a chooser per folder). ``pilDir`` and ``pilfhead`` stay the 100K folder's (pilatus/),
        or the only folder's."""
        dirs=getattr(self,'pilDirs',None)
        if dirs is None:
            dirs=self.pilDirs={}
        home=os.path.dirname(os.path.abspath(self.specFileName))
        names=sorted({self.pilFolderName(n) for n in scans if (self.specPar.get(n,{}) or {}).get('Detector')=='Pilatus'})
        for name in names:
            if name in dirs:
                continue
            path=os.path.join(home,name)
            if QDir(path).exists():
                dirs[name]=path
                continue
            what='Pilatus 1M' if name=='pilatus1m' else 'Pilatus'
            self.messageBox('The folder "%s" was not found beside the SPEC file; please choose the folder with the %s '
                            'images.' % (name,what))
            chosen=QFileDialog.getExistingDirectory(caption='Open the %s folder (%s)' % (what,name))
            dirs[name]=chosen or path
            if not chosen:
                self.messageBox('No %s folder chosen: images of the %s scans cannot be shown.' % (what,what))
        if dirs:
            self.pilDir=dirs.get(self.pilDirName) or next(iter(dirs.values()))
            self.pilfhead=str(self.pilDir)+'/'+paths.base(self.specFileName)+'_SCAN-'

    def pilScanDir(self,scan):
        dirs=getattr(self,'pilDirs',None) or {}
        return dirs.get(self.pilFolderName(scan)) or getattr(self,'pilDir',None) or ''

    def pilScanHead(self,scan):
        """The start of scan ``scan``'s frame file names, in its own folder (F17)."""
        return str(self.pilScanDir(scan))+'/'+paths.base(self.specFileName)+'_SCAN-'

    def pilDrawFrames(self):
        frames=list(self.selectedPilFramesNums)
        # a wheel zoom not reported yet is remembered first, in the axes it was made in (pilViewMoved): the
        # conversion below then takes it to a new Axes choice (#465)
        self.pilFrames.flush_report()
        summed=self.ui.gixSumCheckBox.checkState()!=0
        # what is drawn: every frame per monitor (Monc), absorber and gain, as every reduction
        # is (owner, 2026-11-23: "all data is default normalized by monc"); pilData stays as read
        disp=self.pilDisplayData(frames)
        if summed and not self.checkSameQzs(self.pilSelectedQzs):
            self.pilSetRange([disp[i] for i in frames])
            self.messageBox('Error:: The selected frames have different qz values!!')
            if hasattr(self,'pilMovieTimer'):
                self.pilMoviePlay(False)
            return
        self.pilGeometry()
        axes=str(self.ui.pilAxesComboBox.currentText())
        view,ntiles=self.pilViewChoice()
        mode=display.mode_for(len(frames),view,summed)
        if getattr(self,'pilMovieForce',False) and not summed and len(frames)>=2:
            mode='movie'                     # the Movie button: also for 2 frames
        if mode=='sum':
            shown=[0]
            # ΣN/ΣM of the frames per Monc (F91; the mean with 'sum_all_legacy_average')
            self.sumData=self.pilSumNormalised(frames)[0]
            arrays=[self.sumData]
        elif mode=='movie':
            self.pilMovieIndex=display.step(getattr(self,'pilMovieIndex',0),0,len(frames))
            shown=[self.pilMovieIndex]
            arrays=[disp[frames[self.pilMovieIndex]]]
        else:
            shown=display.sample(len(frames),min(ntiles,display.MAX_TILES))
            arrays=[disp[frames[p]] for p in shown]
        self.pilSetRange([disp[i] for i in frames] if mode!='sum' else arrays)
        for key in ('zoom','home'):          # a zoom made in other axes: the same pixels in these
            z=self.pilDisplay.get(key)
            if z and z.get('axes')!=axes:
                try:
                    old=self.pilExtents(z['axes'])
                    p=shown[0]
                    new=self.pilExtents(axes)
                    z={'axes':axes,'x':list(display.convert_limits(z['x'],(old[0][p],old[1][p]),(new[0][p],new[1][p]))),
                       'y':list(display.convert_limits(z['y'],(old[2][p],old[3][p]),(new[2][p],new[3][p])))}
                except (KeyError,IndexError,TypeError,ValueError):
                    z=None
                self.pilDisplay[key]=z
        self.pilExt=self.pilExtents(axes)
        self.pilExtAxes=axes                 # the Axes choice of the frames drawn: a zoom of them is in it
        log=self.ui.pilLogIntCheckBox.checkState()!=0
        vmin,vmax=self.pilLimits(frames,disp,log)
        self.pilShowLimits(vmin,vmax,log)
        name=display.map_name(str(self.ui.pilCMapComboBox.currentText()))
        cm=mpl.colormaps[name]
        self.pilCmap=cm.with_extremes(bad=cm(0.0))     # the ROI close-up's map (matplotlib until #465 plan 2)
        self.pilMode=mode
        self.pilShown=shown
        bg=len(self.ui.backgroundListWidget.selectedItems())!=0
        panel=self.pilFrames
        self.ui.pilStack.setCurrentWidget(panel)
        panel.set_tiles(len(shown))
        panel.set_aspect(str(self.ui.pilAspectComboBox.currentText()))
        panel.set_scale(log,vmin,vmax,name,display.units(bg,self.pilPer()))     # #433: by the monitor mode
        panel.set_labels(self.pilExt.xlabel,self.pilExt.ylabel)
        self.pilUpdateImages(arrays)
        # the file's name, not its whole path (a long path ran off the canvas)
        title=os.path.basename(str(self.specFileName))+'   S# '+listText(np.sort(self.selectedScanNums))
        if mode=='tiles' and display.tiles_title(len(shown),len(frames)):
            title+='   '+display.tiles_title(len(shown),len(frames))
        panel.set_title(title)
        if mode!='movie' and hasattr(self,'pilMovieTimer'):
            self.pilMoviePlay(False)
        if hasattr(self.ui,'pilMovieSlider'):
            self.pilMovieUpdateBar()

    def pilUpdateImages(self,arrays):
        """The frames ``arrays`` into the panel's tiles (the positions self.pilShown of the selection) with their
        extents, titles, ROI boxes (F71), detector-arm line (Angles) and count-rate cue (F97); then the
        remembered zoom (#465: the panel draws; the zoom, the boxes and the cue are decided here)."""
        e=self.pilExt
        axes=str(self.ui.pilAxesComboBox.currentText())
        frames=list(self.selectedPilFramesNums)
        panel=self.pilFrames
        cued=False
        rois={}                               # position in the selection -> its ROI (F71), for the panel too
        roiset=self.pilRoiSettings()
        for k,arr in enumerate(arrays):
            p=self.pilShown[k]
            extent=(e.x0[p],e.x1[p],e.y0[p],e.y1[p])
            if self.pilMode=='sum':
                rej=self.pilStackRejection(frames)     # F40 (#234): kept, so said once
                n=rej.n_rejected if rej is not None else 0
                title='Sum of %d frames' % len(frames)+(', %d pixel%s left out' % (n,'' if n==1 else 's')
                                                         if n else '')
            else:
                title=self.pilTitle(frames[p])
            panel.set_frame(k,arr,extent,title)
            sat,cue=self.pilSaturationCue(frames if self.pilMode=='sum' else [frames[p]])
            cued=cued or bool(cue)
            boxes=[]
            if self.pilMode!='sum':
                rois[p]=self.pilRoiOf(frames[p],p,roiset)
                boxes=self.pilRoiBoxes(rois[p],extent,arr.shape)
            lines=[(e.arm[p],e.y0[p],e.arm[p],e.y1[p])] if axes=='Angles' else []
            panel.set_overlays(k,boxes=boxes,lines=lines,saturated=sat,note=cue)
            if k==0:
                self.Zdata=arr
                self.extent=list(extent)
        # the cue explained where it is shown (rule 9); no tooltip over the frames otherwise
        self.ui.pilFramesPanel.setToolTip(self.SATURATION_TIP % (display._short(display.SOFT_CPS),
                                          display._short(display.HARD_CPS)) if cued else '')
        self.pilApplyZoom()
        self.pilRoiPanelShow(rois.get(self.pilShown[0]) if self.pilMode!='sum' and self.pilShown else None)

    def pilRoiBoxes(self,roi,extent,shape):
        """The boxes of ``roi`` (pilRoiOf) as the panel outlines them on a frame drawn over ``extent``: the
        signal box, then the two backgrounds, those off the frame left out (R2; any Axes choice: the extent is
        linear in pixels). No boxes ([]) without a ROI (``roi`` then a str: why there is none)."""
        if not isinstance(roi,dict):
            return []
        out=[]
        for k,(name,box) in enumerate(roi['boxes'][:3]):
            on=display.box_on_frame(box,shape)
            if on is not None:
                out.append(dict(rect=display.box_rect(on,extent,shape),role='signal' if k==0 else 'bg',
                                dashed=False))
        return out

    SATURATION_TIP=('Amber pixels: above %s counts per second (the soft limit); red: above %s counts per second, '
                    'an absorber is needed (owner, 2026-11-23, Q-IMG-10). Counts per second are the raw counts over '
                    'the point\'s counting time (SPEC Seconds); whether the detector already corrected its counts '
                    'for rate is not known here. In a sum, any frame above the limit marks the pixel (F97). '
                    "PILATUS3 frames with a camserver header (owner, 2026-12-02, #389): the time is the header's "
                    'Exposure_time; red marks saturated pixels (a full counter reads below Count_cutoff wherever '
                    'the flat field is below 1) and pixels above 0.95 x Count_cutoff / Exposure_time; amber marks '
                    "pixels above 1.5e5 counts per second. The peak pixel's band: green up to 5e4 (camserver's "
                    'correction leaves <= 0.16 %%), target up to 1.5e5 (<= 0.5 %%), amber up to 5e5 (<= 1.4 %%), '
                    'red above (model: 15 %% of the loss corrected; the 200K at 4.5 keV).')

    def pilSeconds(self,i):
        """The counting time of frame i (its point's SPEC 'Seconds'), or None."""
        try:
            return float(self.specData[int(self.pilScanNum[i])]['Seconds'][int(self.pilFrameNum[i])])
        except (KeyError,IndexError,TypeError,ValueError):
            return None

    def pilHeader(self,i):
        """The camserver header of frame i (lss_core.pilatus3.Header, cached per file), or None (#389)."""
        try:
            return pilatus3.read_header(self.pilFileNames[i])
        except (AttributeError,IndexError,KeyError,TypeError):
            return None

    def pilSaturationCue(self,frames):
        """(the pixels of ``frames`` above the count-rate limits as an RGBA overlay, or None; the short note for the
        frame) (F97). Frames with a camserver header get the per-frame limits and the saturated pixels (#389)."""
        soft=hard=None
        limits,top=None,None
        for i in frames:
            h0=self.pilHeader(i)
            s,h,peak=display.saturation(self.pilData[i],self.pilSeconds(i),header=h0)
            if s is None:
                continue
            soft=s if soft is None else (soft|s)
            hard=h if hard is None else (hard|h)
            if pilatus3.hard_cps(h0) is not None:
                lim=display.saturation_limits(h0)
                limits=lim if limits is None else (lim[0],min(limits[1],lim[1]))
                top=peak if top is None else max(top,peak)
        n_soft=0 if soft is None else int(soft.sum())
        n_hard=0 if hard is None else int(hard.sum())
        self.pilSaturated=getattr(self,'pilSaturated',{})
        self.pilSaturated[tuple(frames)]=(n_soft,n_hard)
        rgba=display.saturation_rgba(soft,hard) if n_soft else None
        if limits is not None:
            return rgba,display.saturation_text(n_soft,n_hard,limits[0],limits[1],top_cps=top)
        return rgba,display.saturation_text(n_soft,n_hard)

    def pilFramesShown(self):
        """True when the Pilatus tab shows the frames drawn by pilDrawFrames (not the GID map or GISAXS)."""
        return (getattr(self,'pilMode',None) is not None and self.pilGIDshow==0 and self.pilGISAXSshow==0
                and self.ui.pilStack.currentWidget() is self.ui.pilFramesPanel)

    def pilApplyZoom(self):
        """The remembered view on every frame drawn, or each its whole frame. A wheel zoom the panel has not
        reported yet (it waits for the wheel to stop), or a pan still in progress, is remembered first, so that a
        movie step keeps it (#465 final review: a step in the middle of a pan put the view back)."""
        self.pilFrames.flush_report()
        z=self.pilDisplay.get('zoom')
        if z:
            self.pilFrames.set_view_range((tuple(z['x']),tuple(z['y'])))
        else:
            self.pilFrames.fit_all()

    def pilViewMoved(self,r,how):
        """The user zoomed or panned the frames (the panel's view_changed): remembered and kept; a box drawn with
        the right mouse button is the Home view too (Q9). The zoom is in the Axes choice of the frames drawn
        (pilExtAxes), which a wheel's late report may no longer share with the Axes box. Taken while the panel
        is the page shown, even with the GID map or GISAXS flag already set: their page turn (pilShowPage) flushes
        a wheel's report first. A new SPEC file (pilMode None) drops a late one."""
        if getattr(self,'pilMode',None) is None or self.ui.pilStack.currentWidget() is not self.pilFrames:
            return
        axes=getattr(self,'pilExtAxes',None) or str(self.ui.pilAxesComboBox.currentText())
        z={'axes':axes,'x':[float(t) for t in r[0]],'y':[float(t) for t in r[1]]}
        self.pilDisplay['zoom']=z
        if how=='box':
            self.pilDisplay['home']=dict(z)
        self.pilSaveDisplay()

    def pilCursorMoved(self,k,x,y,value):
        """The readout below the frames: the point and the value of the tile under the cursor (#465; each tile
        its own data, as since B1); the point alone off the frame; nothing once the cursor has left the tiles
        (the panel's cursor(-1, nan, nan, None))."""
        if k<0 or not (np.isfinite(x) and np.isfinite(y)):
            self.ui.pilCursorLabel.setText('')
        elif value is not None:
            self.ui.pilCursorLabel.setText(self.xyzformat%(x,y,value))
        else:
            self.ui.pilCursorLabel.setText('x=%.2f, y=%.2f'%(x,y))

    def pilFitAll(self,*args):
        self.pilFrames.flush_report()        # a wheel zoom not reported yet is remembered before Fit all, not after
        if self.pilGisaxsShown():
            self.pilGisaxs.fit_all()
            return
        if self.pilGidShown():
            self.pilGid.panel.fit_all()      # the whole map; the profiles follow it (views.gid_result)
            return
        if not self.pilFramesShown():        # the empty start-up page or the wait label: nothing to fit
            return
        self.pilDisplay['zoom']=None
        self.pilApplyZoom()
        self.pilSaveDisplay()

    PIL_SAVE_DPI=150

    def pilGisaxsShown(self):
        """True when the Pilatus tab shows the GISAXS panel (#465 plan 2)."""
        return self.ui.pilStack.currentWidget() is self.ui.pilGisaxsPanel and self.pilGISAXSshow!=0

    def pilGidShown(self):
        """True when the Pilatus tab shows the GID patched result's page (#465 plan 2)."""
        return self.ui.pilStack.currentWidget() is self.ui.pilGidPage and self.pilGIDshow!=0

    def pilSaveImage(self,*args):
        """Save image… (#465): the frames shown, as the panel shows them, in a file drawn by matplotlib
        (views.image_save), and GISAXS likewise from its own panel; the GID map and its three profiles in one
        figure laid out as on screen, at the map's zoom (views.gid_result, #465 plan 2). With none shown, no
        dialog: there is nothing to save (#465 final review: it saved the empty matplotlib page)."""
        gisaxs=self.pilGisaxsShown()
        gid=self.pilGidShown()
        if not gisaxs and not gid and not self.pilFramesShown():
            self.saveNotice('Show frames, a GID map or GISAXS first.')
            return
        caption=('Save the GID map and its profiles shown' if gid else 'Save the GISAXS map shown' if gisaxs
                 else 'Save the frames shown')
        name,chosen=QFileDialog.getSaveFileName(self,caption,self.directory,
                                                'PNG (*.png);;PDF (*.pdf);;SVG (*.svg)')[:2]
        name=str(name)
        if not name:
            return
        if not os.path.splitext(name)[1]:       # matplotlib would add .png itself: name the file that is written
            ext=next((e for e in ('.png','.pdf','.svg') if '*'+e in str(chosen)),'.png')
            name+=ext
        from views import image_save, gid_result
        try:
            if gid:
                gid_result.save_image(self.pilGid.state(),name,dpi=self.PIL_SAVE_DPI)
            else:
                image_save.save_image((self.pilGisaxs if gisaxs else self.pilFrames).state(),name,dpi=self.PIL_SAVE_DPI)
        except Exception as e:
            self.notify('The image was not saved: %s' % e)
            return
        self.exportNotice([name])

    def pilHome(self,*args):
        self.pilFrames.flush_report()        # a wheel zoom not reported yet is remembered before Home, not after
        if self.pilGisaxsShown():
            self.pilGisaxs.fit_all()         # GISAXS keeps no zoom between draws: its Home is the whole map
            return
        if self.pilGidShown():
            self.pilGid.panel.fit_all()      # the GID map keeps a zoom only across its redraws: Home is the whole map
            return
        if not self.pilFramesShown():        # the empty start-up page or the wait label: nothing to show whole
            return
        home=self.pilDisplay.get('home')
        if home and home.get('axes')!=str(self.ui.pilAxesComboBox.currentText()):
            self.pilDisplay['zoom']=dict(home)
            self.pilDrawFrames()             # converted to the current axes there
        else:
            self.pilDisplay['zoom']=dict(home) if home else None
            self.pilApplyZoom()
        self.pilSaveDisplay()

    def pilAutoScale(self,*args):
        self.pilDisplay.setdefault('limits',{}).pop(self.pilKind,None)
        self.pilSaveDisplay()
        if self.pilGIDshow==0 and self.pilGISAXSshow==0 and len(self.selectedPilFramesNums)!=0:
            self.pilDrawFrames()
        else:
            self.notify('Auto scale applies to the frames; the GID map and GISAXS views keep their own range.',
                        level='info')

    def pilSliderValues(self):
        """(vmin, vmax) where the two sliders are, the top never below the bottom."""
        log=self.ui.pilLogIntCheckBox.checkState()!=0
        lo=display.slider_value(self.ui.pilMinHorizontalSlider.sliderPosition(),self.imageMin,self.imageMax,log)
        hi=display.slider_value(self.ui.pilMaxHorizontalSlider.sliderPosition(),self.imageMin,self.imageMax,log)
        return display.safe_limits(lo,max(hi,lo),log)

    def pilSlidersLive(self):
        """While a slider moves (#300): the colour limits of the frames shown and the Min and Max fields, no
        recomputation; the limits are kept when the slider is released (updatePilMinSlider/updatePilMaxSlider)."""
        if not self.pilFramesShown() or not hasattr(self,'imageMax'):
            return
        vmin,vmax=self.pilSliderValues()
        self.ui.pilMinLineEdit.setText('%.6g' % vmin)
        self.ui.pilMaxLineEdit.setText('%.6g' % vmax)
        s=self.pilFrames.scale()
        log=self.ui.pilLogIntCheckBox.checkState()!=0   # the scale pilSliderValues made the limits for
        self.pilFrames.set_scale(log,vmin,vmax,s['cmap'],s['unit'])

    def pilFullScale(self,*args):
        """The colour scale over the frames' whole range, the ends of the sliders (#300), kept like a typed one."""
        if not (self.pilGIDshow==0 and self.pilGISAXSshow==0 and len(self.selectedPilFramesNums)!=0):
            self.notify('Full scale applies to the frames; the GID map and GISAXS views keep their own range.',
                        level='info')
            return
        log=self.ui.pilLogIntCheckBox.checkState()!=0
        vmin,vmax=display.safe_limits(self.imageMin,self.imageMax,log)
        self.pilDisplay.setdefault('limits',{})[self.pilKind]=[vmin,vmax]
        self.pilSaveDisplay()
        self.pilDrawFrames()

    def pilLimitsTyped(self):
        """Min or Max typed (Enter) or set by a slider: kept for this kind of frame (F88)."""
        if not (self.pilGIDshow==0 and self.pilGISAXSshow==0 and len(self.selectedPilFramesNums)!=0):
            self.update2dPlots()
            return
        try:
            vmin=float(self.ui.pilMinLineEdit.text())
            vmax=float(self.ui.pilMaxLineEdit.text())
        except ValueError:
            self.notify('Min and Max must be numbers: the limits were not changed.')
            return
        self.pilDisplay.setdefault('limits',{})[self.pilKind]=[vmin,vmax]
        self.pilSaveDisplay()
        self.pilDrawFrames()

    def pilMovieShow(self):
        """The Movie button: the selected frames as a movie, also for 2 frames (F69). The movie no
        longer sets Axes to Q nor ticks Pinhole behind the user's back, and does not block."""
        if self.det!='Pilatus' or len(self.selectedPilFramesNums)==0:
            self.messageBox('Please select Pilatus images first!')
            return
        if len(self.selectedPilFramesNums)<2:
            self.notify('A movie needs 2 or more frames selected.',level='info')
            return
        if self.ui.gixSumCheckBox.checkState()!=0:
            self.notify('"Sum All" is on: the summed frame is shown, not a movie.',level='info')
            return
        self.pilMovieForce=True
        self.pilMovieIndex=0
        self.pilGIDshow=0
        self.pilGISAXSshow=0
        self.pilDrawFrames()
        self.pilMoviePlay(True)

    # ---- the movie (F69; owner Q7, 2026-11-23: a movie whenever 3 or more frames are selected,
    # 5 or more since 2026-12-06 (3 or 4 are tiled);
    # space pauses or plays; any arrow key pauses, then steps: up, back, left backward in time;
    # down, forward, right forward) ----

    def initPilMovie(self):
        from PyQt5.QtWidgets import QHBoxLayout, QPushButton, QSlider, QLabel, QComboBox, QCheckBox
        self.pilMovieIndex=0
        self.pilMovieForce=False
        self.pilMovieTimer=QTimer(self)
        self.pilMovieTimer.timeout.connect(self.pilMovieTick)
        self.pilMoviePending=False          # #427: a movie waiting for its tab
        self.ui.PlotWidget.currentChanged.connect(self.pilTabShown)
        host=self.ui.pilViewHost
        row=QHBoxLayout()
        row.setSpacing(4)
        view=QComboBox(host)
        view.setObjectName('pilViewComboBox')
        for text,data in (('Movie','movie'),('Tiles: 4','tiles4'),('Tiles: 6','tiles6')):
            view.addItem(text,data)
        addendumtip.tip(view,'How the selected frames are shown: as a movie, or as 4 or 6 tiles.','pilatus.view')
        back=QPushButton('◀',host)
        back.setObjectName('pilMovieBackPushButton')
        back.setToolTip('One frame back (also the Left, Up and Back keys when the image has the focus; any of '
                        'them pauses first)')
        play=QPushButton('▶',host)
        play.setObjectName('pilMoviePlayPushButton')
        addendumtip.tip(play,'Play or pause the movie (also the space bar when the image has the focus).','pilatus.movie-play')
        fwd=QPushButton('▶|',host)
        fwd.setObjectName('pilMovieForwardPushButton')
        fwd.setToolTip('One frame forward (also the Right, Down and Forward keys when the image has the focus; '
                       'any of them pauses first)')
        for b in (back,play,fwd):
            b.setMaximumWidth(44)
        slider=QSlider(Qt.Horizontal,host)
        slider.setObjectName('pilMovieSlider')
        slider.setToolTip('The frame shown, in the order of the selection; the image list marks it as the '
                          'current row (the selection itself does not change)')
        counter=QLabel('– / –',host)
        counter.setObjectName('pilMovieCounterLabel')
        counter.setToolTip('Position of the frame shown in the selection')
        speed=QComboBox(host)
        speed.setObjectName('pilMovieSpeedComboBox')
        for f in display.SPEEDS_FPS:
            speed.addItem('%g fps' % f,f)
        addendumtip.tip(speed,'Frames per second of the movie.','pilatus.movie-speed')
        loop=QCheckBox('Loop',host)
        loop.setObjectName('pilMovieLoopCheckBox')
        loop.setToolTip('Start again from the first frame after the last; off: the movie stops on the last frame '
                        '(space plays it again). Kept between sessions')
        info=QLabel('',host)
        info.setObjectName('pilMovieInfoLabel')
        addendumtip.tip(info,'The scan, point, Qz or 2θ, time, absorber and monitor of the frame shown.','pilatus.movie-info')
        info.setMinimumWidth(60)
        for wgt in (view,back,play,fwd):
            row.addWidget(wgt)
        row.addWidget(slider,1)
        for wgt in (counter,speed,loop):
            row.addWidget(wgt)
        row.addWidget(info,2)
        host.layout().insertLayout(1,row)
        for name,wgt in (('pilViewComboBox',view),('pilMovieBackPushButton',back),('pilMoviePlayPushButton',play),
                         ('pilMovieForwardPushButton',fwd),('pilMovieSlider',slider),
                         ('pilMovieCounterLabel',counter),('pilMovieSpeedComboBox',speed),
                         ('pilMovieLoopCheckBox',loop),('pilMovieInfoLabel',info)):
            setattr(self.ui,name,wgt)
        self.pilApplyMovieSettings()
        view.currentIndexChanged.connect(self.pilViewChanged)
        back.clicked.connect(lambda *a:self.pilMovieStep(-1))
        fwd.clicked.connect(lambda *a:self.pilMovieStep(1))
        play.clicked.connect(lambda *a:self.pilMoviePlay(None))
        slider.valueChanged.connect(self.pilMovieSliderMoved)
        speed.currentIndexChanged.connect(self.pilMovieSettingsChanged)
        loop.stateChanged.connect(self.pilMovieSettingsChanged)
        keys=self.pilFrames.glw
        keys.setFocusPolicy(Qt.StrongFocus)
        keys.installEventFilter(self)
        self.pilMovieBar(False)

    def pilApplyMovieSettings(self):
        d=self.pilDisplay
        for box,val in ((self.ui.pilViewComboBox,d.get('view','movie')),
                        (self.ui.pilMovieSpeedComboBox,float(d.get('fps',display.DEFAULT_FPS)))):
            k=box.findData(val)
            box.blockSignals(True)
            box.setCurrentIndex(k if k>=0 else 0 if box is self.ui.pilViewComboBox else
                                box.findData(display.DEFAULT_FPS))
            box.blockSignals(False)
        self.ui.pilMovieLoopCheckBox.blockSignals(True)
        self.ui.pilMovieLoopCheckBox.setChecked(bool(d.get('loop',False)))
        self.ui.pilMovieLoopCheckBox.blockSignals(False)

    def pilMovieSettingsChanged(self,*args):
        self.pilDisplay['fps']=float(self.ui.pilMovieSpeedComboBox.currentData())
        self.pilDisplay['loop']=self.ui.pilMovieLoopCheckBox.isChecked()
        if self.pilMovieTimer.isActive():
            self.pilMovieTimer.start(self.pilMovieInterval())
        self.pilSaveDisplay()

    def pilViewChanged(self,*args):
        self.pilDisplay['view']=str(self.ui.pilViewComboBox.currentData())
        self.pilMovieForce=False
        self.pilSaveDisplay()
        self.pilMoviePlay(False)
        self.update2dPlots()

    def pilMovieInterval(self):
        try:
            return int(round(1000.0/float(self.ui.pilMovieSpeedComboBox.currentData())))
        except (TypeError,ValueError,ZeroDivisionError):
            return 500

    # #427 (owner, 2026-12-03): kinds whose selection stays on the tab on show (SpecPlot after a scan is picked):
    # an sh scan (its frames are the direct beam being cut) and a reflectivity
    PIL_STAY_KINDS=('ref','direct')

    def pilShowTab(self):
        """The tab after a new frame selection (#427): the GID tab stays when it is on show, and so does the tab
        on show for an sh scan or a reflectivity (PIL_STAY_KINDS); a GID burn opens the GID tab (showGidBurn);
        other kinds open the Pilatus tab, as before."""
        tabs=self.ui.PlotWidget
        cur=tabs.currentWidget()
        if getattr(self,'gidTab',None) is not None and cur is self.gidTab:
            return
        if getattr(self,'pilKind','other') in self.PIL_STAY_KINDS+('burn-gid',):
            return
        tabs.setCurrentWidget(self.ui.pilatusTab)

    def pilTabShown(self,_index=None):
        """A movie held while another tab was on show (#427) starts when the Pilatus tab is shown; a movie playing
        when its tab is left pauses (nothing is drawn unseen) and plays again on the way back."""
        if self.ui.PlotWidget.currentWidget() is not self.ui.pilatusTab:
            timer=getattr(self,'pilMovieTimer',None)
            if timer is not None and timer.isActive():
                self.pilMoviePlay(False)
                self.pilMoviePending=True
            return
        if not getattr(self,'pilMoviePending',False):
            return
        self.pilMoviePending=False
        if self.pilMovieOn():
            self.pilMoviePlay(True)

    def pilMovieOn(self):
        """True while the frames' panel shows the frames as a movie."""
        return self.pilFramesShown() and getattr(self,'pilMode','')=='movie'

    def pilMovieBar(self,on):
        for w in (self.ui.pilMovieBackPushButton,self.ui.pilMoviePlayPushButton,self.ui.pilMovieForwardPushButton,
                  self.ui.pilMovieSlider):
            w.setEnabled(on)
        if not on:
            self.ui.pilMovieCounterLabel.setText('– / –')
            self.ui.pilMovieInfoLabel.setText('')
            self.ui.pilMoviePlayPushButton.setText('▶')

    def pilMoviePlay(self,on=None):
        """Play (True), pause (False) or toggle (None)."""
        if on is None:
            on=not self.pilMovieTimer.isActive()
        if on and self.pilMovieOn():
            n=len(self.selectedPilFramesNums)
            if self.pilMovieIndex>=n-1 and not self.ui.pilMovieLoopCheckBox.isChecked():
                self.pilMovieShowFrame(0)        # at the end: play from the start
            self.pilMovieTimer.start(self.pilMovieInterval())
            self.ui.pilMoviePlayPushButton.setText('❚❚')
        else:
            self.pilMovieTimer.stop()
            self.ui.pilMoviePlayPushButton.setText('▶')

    def pilMovieTick(self):
        if not self.pilMovieOn():
            self.pilMoviePlay(False)
            return
        n=len(self.selectedPilFramesNums)
        k=display.step(self.pilMovieIndex,1,n,self.ui.pilMovieLoopCheckBox.isChecked())
        if k==self.pilMovieIndex:
            self.pilMoviePlay(False)          # the last frame, no loop: stop there
            return
        self.pilMovieShowFrame(k)

    def pilMovieStep(self,delta):
        """Pause, then one frame back (-1) or forward (+1)."""
        self.pilMoviePlay(False)
        if self.pilMovieOn():
            n=len(self.selectedPilFramesNums)
            self.pilMovieShowFrame(display.step(self.pilMovieIndex,delta,n,self.ui.pilMovieLoopCheckBox.isChecked()))

    def pilMovieSliderMoved(self,value):
        if self.pilMovieOn() and value!=self.pilMovieIndex:
            self.pilMovieShowFrame(value)

    def pilMovieShowFrame(self,k):
        """Frame ``k`` of the selection into the panel's tile: the tile, zoom, scale and map stay."""
        frames=list(self.selectedPilFramesNums)
        if not frames:
            return
        k=display.step(k,0,len(frames))
        self.pilMovieIndex=k
        if self.pilMovieOn():
            disp=self.pilDisplayData(frames)
            self.pilShown=[k]
            self.pilUpdateImages([disp[frames[k]]])     # #465: one set_frame on the panel (the ROI close-up's
            #                                             matplotlib redraw is most of a step: 72 ms with it, 26 without)
        self.pilMovieUpdateBar()

    def pilMovieUpdateBar(self):
        frames=list(self.selectedPilFramesNums)
        on=self.pilMovieOn() and len(frames)>0
        self.pilMovieBar(on)
        if not on:
            return
        k=self.pilMovieIndex
        s=self.ui.pilMovieSlider
        s.blockSignals(True)
        s.setRange(0,len(frames)-1)
        s.setValue(k)
        s.blockSignals(False)
        self.ui.pilMovieCounterLabel.setText('%d / %d' % (k+1,len(frames)))
        self.ui.pilMovieInfoLabel.setText(self.pilFrameText(k))
        lw=self.ui.imageListWidget
        try:
            from PyQt5.QtCore import QItemSelectionModel
            lw.setCurrentRow(int(frames[k]),QItemSelectionModel.NoUpdate)   # marks the row, keeps the selection
            lw.scrollToItem(lw.item(int(frames[k])))
        except Exception:
            pass

    def pilFrameText(self,k):
        """The metadata line of the frame at position ``k`` of the selection (lss_core.display.frame_text)."""
        frames=list(self.selectedPilFramesNums)
        i=frames[k]
        try:
            scan,point=self.pilScanNum[i],self.pilFrameNum[i]
        except IndexError:
            return ''
        t=None
        try:
            t0=self.scanTimes(self.pilScanNum[frames[0]]).start[self.pilFrameNum[frames[0]]]
            t=float(self.scanTimes(scan).start[point])-float(t0)
        except Exception:
            t=None
        try:
            absn=self.specPar[scan].get('Absorber')
        except Exception:
            absn=None
        return display.frame_text(scan,point,self.pilFrameKind(i),qz=self.pilFileQzs[i],
                                  tth_deg=float(np.degrees(self.pil_Dth[i])),t_s=t,absorber=absn,
                                  monc=float(self.pilMonc[i]))

    def pilMovieKey(self,event):
        """Q7 keys on the image; True when the key was used."""
        names={Qt.Key_Space:'space',Qt.Key_Up:'up',Qt.Key_Left:'left',Qt.Key_Back:'back',Qt.Key_Down:'down',
               Qt.Key_Right:'right',Qt.Key_Forward:'forward'}
        act=display.key_action(names.get(event.key(),''))
        if act is None or not self.pilMovieOn():
            return False
        if act=='toggle':
            self.pilMoviePlay(None)
        else:
            self.pilMovieStep(act)
        return True

    # ---- the reflectivity ROI close-up (F71; image_display.md §2.4 R1-R6). Owner, 2026-11-23: a side
    # panel, always visible beside the frame, the same for both tabs (Q-IMG-7); one panel, the box moved to
    # the found peak and the old box dashed (Q-IMG-16); the cue thresholds 25 %, 1 %, 2 px (Q-IMG-7).
    # Display only: the sums shown are the reduction's own (sumROI, netROI), made on a detector of the
    # display's (self._roiDetector), so the window's own detector state is never touched.

    def initRoiPanels(self):
        from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QSplitter, QSizePolicy,
                                     QPushButton)
        from mplwidget import MplCanvas
        from views.image import ImagePanel
        self._roiDetector=TwoDDetector('Pilatus')

        def tipped(prefix,w,short,key):
            """Each tab's panel, built by the same code, has the short tooltip and an Addendum entry of its own:
            ``key`` is the Pilatus tab's (pilatus.roi-…), the Reflectivity tab's is ref.roi-… (tranche 2)."""
            addendumtip.tip(w,short,key if prefix=='pil' else key.replace('pilatus.','ref.',1))

        def parts(prefix,host):
            log=QCheckBox('Log',host)
            tipped(prefix,log,'Log colour scale of the ROI close-up and its profiles.','pilatus.roi-log')
            numbers=QLabel('',host)
            cues=QLabel('',host)
            cues.setWordWrap(True)
            cursor=QLabel('',host)
            cursor.setToolTip('The pixel under the cursor on the close-up (column, row: value, in the units of its '
                              'colour bar), or the profile value under it')
            pers=QCheckBox('per s',host)
            tipped(prefix,pers,'Show the ROI numbers as raw counts per second.','pilatus.roi-per-second')
            fit=QPushButton('Fit',host)
            tipped(prefix,fit,'Show the close-up\'s region again after a zoom or a drag.','pilatus.roi-fit')
            fit.setSizePolicy(QSizePolicy.Fixed,QSizePolicy.Fixed)
            for name,w in (('RoiLogCheckBox',log),('RoiNumbersLabel',numbers),('RoiCuesLabel',cues),
                           ('RoiCursorLabel',cursor),('RoiPerSecondCheckBox',pers),('RoiFitPushButton',fit)):
                w.setObjectName(prefix+name)
                setattr(self.ui,prefix+name,w)
            for w in (numbers,cues,cursor):
                w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
                w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            return log,numbers,cues,cursor,pers,fit

        def views(prefix,host):
            """The close-up's frame (an image panel, one tile) and its profiles' canvas (#465 plan 2)."""
            image=ImagePanel(host)
            image.setObjectName(prefix+'RoiImage')
            tipped(prefix,image,'The frame zoomed to the signal box and both background boxes.','pilatus.roi-closeup')
            setattr(self.ui,prefix+'RoiImage',image)
            canvas=MplCanvas()
            canvas.setObjectName(prefix+'RoiCanvas')
            tipped(prefix,canvas,'The profiles of the close-up: columns and rows summed over the signal box.',
                   'pilatus.roi-profiles')
            setattr(self.ui,prefix+'RoiCanvas',canvas)
            return image,canvas

        # the Pilatus tab: a panel beside the frame, in a splitter (either side can be widened); the frame above
        # its profiles
        host=self.ui.pilViewHost
        panel=QWidget()
        panel.setObjectName('pilRoiPanel')
        self.ui.pilRoiPanel=panel
        image,canvas=views('pil',panel)
        image.setMinimumSize(180,140)
        canvas.setMinimumSize(180,160)
        log,numbers,cues,cursor,pers,fit=parts('pil',panel)
        v=QVBoxLayout(panel)
        v.setContentsMargins(0,0,0,0)
        views_split=QSplitter(Qt.Vertical)                 # #585: the close-up above its profiles, either taller
        views_split.setObjectName('pilRoiViewSplitter')
        views_split.addWidget(image)
        views_split.addWidget(canvas)
        canvas.plot_key='pilRoiPanel'                      # its plots' keys as in its panel before
        self.keepSplitter(views_split,[200,300],'Drag to share the height between the close-up (above) and its '
                                                'profiles (below); kept between sessions',least=100)
        v.addWidget(views_split,1)
        row=QHBoxLayout()
        row.addWidget(log)
        row.addWidget(pers)
        row.addWidget(fit)
        row.addWidget(cursor,1)
        v.addLayout(row)
        numbers.setWordWrap(True)
        v.addWidget(numbers)
        v.addWidget(cues)
        split=QSplitter(Qt.Horizontal)
        split.setObjectName('pilRoiSplitter')
        self._replaceInLayout(host,split)
        split.addWidget(host)
        split.addWidget(panel)
        split.setStretchFactor(0,3)
        split.setStretchFactor(1,1)
        self.keepSplitter(split,[3000,1000],'Drag to share the width between the frames (left) and the close-up of the '
                                            'signal box with its profiles (right); kept between sessions',least=120)
        self.pilRoi=RoiPanel(image,canvas,numbers,cues,cursor,log,wide=False)
        fit.clicked.connect(self.pilRoi.fit)
        # the Reflectivity tab: the same panel in a host that takes the place of the .ui's empty placeholder (no
        # toolbar: the panel zooms with the wheel, Fit shows the region again), the frame on the left, the
        # profiles on the right, the labels on one row below them as before; self.ui.refADDataPlotWidget names it
        old=self.ui.refADDataPlotWidget
        rhost=QWidget()
        rhost.setSizePolicy(old.sizePolicy())
        rimage,rcanvas=views('ref',rhost)
        rcanvas.plot_first=1                 # plot 0 of this canvas was the image: the profiles keep keys 1 and 2
        rimage.setMinimumSize(180,120)       # never squeezed to nothing beside the profiles on a short tab
        rlog,rnumbers,rcues,rcursor,rpers,rfit=parts('ref',rhost)
        rv=QVBoxLayout(rhost)
        rv.setContentsMargins(0,0,0,0)
        body=QSplitter(Qt.Horizontal)                      # #585: the close-up beside its profiles, either wider
        body.setObjectName('refRoiSplitter')
        body.addWidget(rimage)
        body.addWidget(rcanvas)
        rcanvas.plot_key='refADDataPlotWidget'             # its plots' keys as in its host before (Plot options)
        self.keepSplitter(body,[967,644],'Drag to share the width between the close-up of the frame (left) and its '
                                         'profiles (right); kept between sessions',least=120)
        rv.addWidget(body,1)
        row=QHBoxLayout()
        for w,stretch in ((rlog,0),(rpers,0),(rfit,0),(rnumbers,2),(rcues,3),(rcursor,1)):
            row.addWidget(w,stretch)
        rv.addLayout(row)
        self._replaceInLayout(old,rhost)
        old.hide()
        old.setObjectName('')
        old.setParent(None)
        old.deleteLater()
        rhost.setObjectName('refADDataPlotWidget')
        self.ui.refADDataPlotWidget=rhost
        self.refRoi=RoiPanel(rimage,rcanvas,rnumbers,rcues,rcursor,rlog,wide=True)
        rfit.clicked.connect(self.refRoi.fit)
        self.roiApplySettings()
        for box in (log,rlog):
            box.stateChanged.connect(self.roiLogChanged)
        for box in (pers,rpers):
            box.stateChanged.connect(self.roiPerSecondChanged)
        for sig in (self.ui.refSlitLineEdit.returnPressed,self.ui.refBGOffLineEdit.returnPressed,
                    self.ui.refBGDirComboBox.currentIndexChanged,self.ui.pilLowQzCorCheckBox.stateChanged):
            sig.connect(self.pilRoiSettingsChanged)
        panel.setVisible(False)          # until reflectivity frames are shown

    @staticmethod
    def _layoutHolding(widget):
        """The layout (of its parent, or nested in it) that holds ``widget``, or None."""
        def walk(lay):
            if lay is None:
                return None
            if lay.indexOf(widget)>=0:
                return lay
            for k in range(lay.count()):
                found=walk(lay.itemAt(k).layout())
                if found is not None:
                    return found
            return None
        parent=widget.parentWidget()
        return walk(parent.layout()) if parent is not None else None

    def _replaceInLayout(self,old,new):
        """``new`` takes ``old``'s place in the layout that holds it (a grid cell or a box position, stretch 1);
        False when no layout holds ``old``."""
        layout=self._layoutHolding(old)
        if layout is None:
            return False
        if hasattr(layout,'getItemPosition'):
            pos=layout.getItemPosition(layout.indexOf(old))
            layout.removeWidget(old)
            layout.addWidget(new,*pos)
        else:
            k=layout.indexOf(old)
            layout.removeWidget(old)
            layout.insertWidget(k,new,1)
        return True

    # ---- #585 (owner, 2026-12-11): every large division of a tab a splitter, its sizes kept between sessions ----

    # preference 'splitter_sizes': {splitter's objectName: [sizes]}; the MCA spectra's split keeps 'mca_split'
    SPLITTER_HANDLE=7
    SPLITTER_LEAST=60                   # px along the splitter for a child that has no least size of its own
    SPLITTER_MAX=100000                 # px: a kept size above it is not a size (a corrupt file), the default is used
    SPLITTER_SAVE_MS=300                # a drag's sizes written once it has paused this long (and at the close)

    def keepSplitter(self,split,default,tips,key=None,least=None):
        """``split`` (a QSplitter whose objectName ends in Splitter) the same way as every splitter of the window: no
        child can be dragged away, a 7 px handle drawn grey (blue under the mouse), each handle's tooltip (``tips``:
        one text, or one per handle), and its sizes kept between sessions under the preference 'splitter_sizes' by its
        name (``key``: its own preference, a list, instead). A kept value is used only when it has a size for every
        child, each a whole number of px above 0 and at most SPLITTER_MAX; else ``default`` (None: the sizes Qt
        gives). Each child is at least ``least`` px (SPLITTER_LEAST) along it, or what its controls need."""
        split.setChildrenCollapsible(False)
        split.setHandleWidth(self.SPLITTER_HANDLE)
        split.setToolTip('')
        for k in range(split.count()):
            self._splitterFloor(split.widget(k),split.orientation(),least or self.SPLITTER_LEAST)
        self._drawSplitterHandles(split)
        if isinstance(tips,str):
            tips=[tips]*(split.count()-1)
        for k,tip in enumerate(tips,1):
            if k<split.count():
                split.handle(k).setToolTip(tip)
        kept=self.keptSplitterSizes(split,key)
        if kept or default is not None:
            split.setSizes(kept or [int(v) for v in default])
        split.splitterMoved.connect(lambda *_a,s=split,k=key:self.splitterSizesChanged(s,k))
        return split

    def _drawSplitterHandles(self,split):
        """#585 review I1: the native Windows style paints a splitter's handle as the window's background, so a
        division that can be dragged looked like one that can't. Each handle takes a sheet of its own
        (ngui.theme.handle_sheet): on the splitter, a sheet would reach every control of its panes and change their
        sizes (a spin box 56 -> 46 px, measured). Handles made later (a child added) are drawn too."""
        from ngui import theme
        sheet=theme.handle_sheet()
        for k in range(split.count()):
            split.handle(k).setStyleSheet(sheet)
        if getattr(self,'_handleFilter',None) is None:
            self._handleFilter=_SplitterHandleSheet(sheet,self)
        split.installEventFilter(self._handleFilter)

    def keptSplitterSizes(self,split,key=None):
        """The sizes kept for ``split``, or None when none are kept or they don't fit it (keepSplitter)."""
        if key:
            got=self.prefs.get(key)
        else:
            kept=self.prefs.get('splitter_sizes')
            got=kept.get(split.objectName()) if isinstance(kept,dict) else None
        if not isinstance(got,(list,tuple)) or len(got)!=split.count():
            return None
        import math
        def size(v):            # an int of 2**64 or more made np.isfinite raise: floats only are checked for it
            if isinstance(v,bool) or not isinstance(v,(int,float)):
                return False
            if isinstance(v,float) and not math.isfinite(v):
                return False
            return 1<=v<=self.SPLITTER_MAX and v==int(v)
        if not all(size(v) for v in got):
            return None
        return [int(v) for v in got]

    def splitterSizesChanged(self,split,key=None):
        """A drag moved ``split``: its sizes written once the drag has paused (SPLITTER_SAVE_MS), not at every step
        of it (each step rewrote the preferences file, #585 review M1); flushSplitterSizes writes them at once."""
        pending=self.__dict__.setdefault('splitterPending',{})
        pending[(key,split.objectName() if not key else key)]=[int(v) for v in split.sizes()]
        timer=getattr(self,'splitterSaveTimer',None)
        if timer is None:
            timer=self.splitterSaveTimer=QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(self.SPLITTER_SAVE_MS)
            timer.timeout.connect(self.flushSplitterSizes)
        timer.start()

    def flushSplitterSizes(self):
        """Write the sizes of the splitters dragged since the last write (the preferences file once)."""
        timer=getattr(self,'splitterSaveTimer',None)
        if timer is not None:
            timer.stop()
        pending=getattr(self,'splitterPending',None)
        if not pending:
            return
        self.splitterPending={}
        named={name:sizes for (key,name),sizes in pending.items() if not key}
        for (key,_name),sizes in pending.items():
            if key:
                self.setPreference(key,sizes)
        if named:
            kept=self.prefs.get('splitter_sizes')
            kept=dict(kept) if isinstance(kept,dict) else {}   # a new dict: setPreference skips an unchanged value
            kept.update(named)
            self.setPreference('splitter_sizes',kept)   # literal: tests/test_preferences_kept.py reads the key

    @staticmethod
    def _splitterFloor(w,orientation,least):
        """At least ``least`` px along the splitter for ``w``, unless it needs more already (its controls' own least
        size, or a least size set before): an explicit least size would let a splitter squeeze its controls."""
        horizontal=orientation==Qt.Horizontal
        hint=w.minimumSizeHint()
        has=max(hint.width() if horizontal else hint.height(),w.minimumWidth() if horizontal else w.minimumHeight())
        if has<least:
            if horizontal:
                w.setMinimumWidth(int(least))
            else:
                w.setMinimumHeight(int(least))

    @staticmethod
    def _layoutItemIndex(layout,part):
        """The index in ``layout`` of the item holding ``part`` (a widget or a layout), or -1."""
        for k in range(layout.count()):
            it=layout.itemAt(k)
            if it.widget() is part or it.layout() is part:
                return k
        return -1

    def _splitLayout(self,layout,panes,orientation,name,minimum=100):
        """A QSplitter named ``name`` takes the place of ``panes`` in ``layout`` (a box: at the first pane's place,
        stretch 1; a grid: over the cells they spanned). A pane is a widget, a layout, or a tuple of them laid
        side by side along the splitter in a widget of its own (margins 0). Each pane's least size along the
        splitter is ``minimum`` (one number or one per pane; None: its own), never below what its controls need.
        Object names are kept; keepSplitter is still to be called."""
        from PyQt5.QtWidgets import QSplitter, QWidget, QHBoxLayout, QVBoxLayout
        parts=[p for pane in panes for p in (pane if isinstance(pane,tuple) else (pane,))]
        grid=hasattr(layout,'getItemPosition')
        at=None
        cells=[]
        for p in parts:
            k=self._layoutItemIndex(layout,p)
            if k<0:
                raise ValueError('%s: not in %s' % (p.objectName(),layout.objectName()))
            if grid:
                cells.append(layout.getItemPosition(k))
            elif at is None or k<at:
                at=k
        for p in parts:
            if isinstance(p,QWidget):
                layout.removeWidget(p)
            else:
                layout.removeItem(p)
                p.setParent(None)
        split=QSplitter(orientation)
        split.setObjectName(name)
        mins=minimum if isinstance(minimum,(list,tuple)) else [minimum]*len(panes)
        for pane,least in zip(panes,mins):
            if isinstance(pane,(tuple,)) or not isinstance(pane,QWidget):
                w=QWidget()
                box=QHBoxLayout(w) if orientation==Qt.Horizontal else QVBoxLayout(w)
                box.setContentsMargins(0,0,0,0)
                for p in (pane if isinstance(pane,tuple) else (pane,)):
                    if isinstance(p,QWidget):
                        box.addWidget(p)
                    else:
                        box.addLayout(p)
            else:
                w=pane
            split.addWidget(w)
            if least is not None:
                self._splitterFloor(w,orientation,least)
        if grid:
            r0=min(c[0] for c in cells)
            c0=min(c[1] for c in cells)
            r1=max(c[0]+c[2] for c in cells)
            c1=max(c[1]+c[3] for c in cells)
            layout.addWidget(split,r0,c0,r1-r0,c1-c0)
        else:
            layout.insertWidget(at,split,1)
        return split

    TAB_WIDGETS=('PlotWidget','refDataTabWidget','mcaSubTabWidget','burnTabWidget')

    def initTabLook(self):
        """#585 (owner, 2026-12-11: "make the look of the tabs per se more easy to see, like the experimental view"):
        the Experiment layout's tab rules (ngui.theme.tab_sheet) on the window's tab bar and its tabs' sub-tab bars
        (TAB_WIDGETS; the burn test's, built later, in setupBurnTrends). Each bar takes the sheet itself: on the tab
        widget, a sheet reaches every control of its pages and changed their sizes (theme.tab_sheet)."""
        for name in self.TAB_WIDGETS:
            tabs=self.findChild(QTabWidget,name)
            if tabs is not None:
                self.styleTabBar(tabs)

    def styleTabBar(self,tabs):
        from ngui import theme
        pt=QApplication.font('QTabBar').pointSizeF()       # the tabs' size as before (F111: the menu bar's)
        tabs.tabBar().setStyleSheet(theme.tab_sheet(tabs.objectName(),font_pt=pt if pt>0 else None,pane=False))

    WRAP_ROWS=(('horizontalLayout_29','pilToolsRow',(('gidComboBox','gidPatchPushButton','gidWorksheetPushButton'),
                                                     ('pilCutDirComboBox','cutAxisComboBox'))),
               ('horizontalLayout_16','refToolsRow',(('label_14','refQoffLineEdit','refQoffModeComboBox',
                                                      'refSigmaQLabel'),
                                                     ('refRRFCheckBox','refRrfResolutionCheckBox'))),
               ('horizontalLayout_30','plotToolsRow',()))   # each row's controls kept on one line: what the owner
                                                            # placed side by side (Q-GID-1/5, F79, F97)

    def initWrapRows(self):
        """#587: the window was at least 3180 px wide at 175 % scaling, wider than the owner's portrait monitor
        (2160 px): the Pilatus tab's tool row (2640 px), the Reflectivity tab's export and display row (2020 px) and
        the Plot tab's buttons set it. Those rows wrap now (flowrow.wrap_row: one line on a wide window, more on a
        narrow one, a label kept with its field), and the Dynamics and GID tabs' one-line notes wrap their words."""
        import flowrow
        self.wrapRows={}
        for lay,name,together in self.WRAP_ROWS:
            row=getattr(self.ui,lay,None)
            if row is not None:
                self.wrapRows[name]=flowrow.wrap_row(row,name,together)
        for tab in (getattr(self,'dynamicsTab',None),getattr(self,'gidTab',None)):
            for label in (tab.findChildren(QLabel) if tab is not None else []):
                if label.objectName() in ('dynamicsInfoLabel','gidInfoLabel'):
                    label.setWordWrap(True)

    def initSplitters(self):
        """#585: the large divisions of the Reflectivity, MCA, Plot and 2D_Plot tabs, fixed in mainwindow.ui's layouts
        until then, made splitters after setupUi (the Pilatus, GID, Compare, Dynamics and burn splitters are made with
        their tabs). The default sizes are what the window showed before, in proportion."""
        u=self.ui
        V,H=Qt.Vertical,Qt.Horizontal
        # the sidebar beside the tabs, and its scan, frame and background lists (the .ui's splitter_3 and splitter,
        # named as the others, still ui.splitter_3 and ui.splitter): no default, so they open as before (the lists'
        # #434 sizing, sizeLeftPanel, until a kept value or a drag)
        u.splitter_3.setObjectName('sidebarSplitter')
        self.keepSplitter(u.splitter_3,None,'Drag to share the width between the lists (left) and the tabs (right); '
                                            'kept between sessions')
        u.splitter.setObjectName('sidebarListsSplitter')
        self.keepSplitter(u.splitter,None,
                          ['Drag to share the height between the scan list (above) and the frame list (below); kept '
                           'between sessions',
                           'Drag to share the height between the frame list (above) and the background list (below); '
                           'kept between sessions'])
        # Reflectivity: the Qz list with its settings | the frame's close-up | the bad pixels, side by side; that row
        # (with the point's values below it) above the data, curve and files (splitter_2) and the patch's line
        u.refQzListWidget.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Expanding)   # widened by the handle
        split=self._splitLayout(u.horizontalLayout_21,[(u.refQzListWidget,u.verticalLayout_3),
                                                        u.refADDataPlotWidget,u.verticalLayout_10],H,
                                'refTopSplitter',minimum=[None,240,80])
        self.keepSplitter(split,[760,1620,260],
                          ['Drag to share the width between the Qz list with its settings (left) and the close-up of '
                           'the frame (right); kept between sessions',
                           'Drag to share the width between the close-up of the frame (left) and the bad pixels '
                           '(right); kept between sessions'])
        u.refTopSplitter=split
        u.line_2.hide()                 # the splitter's handle is the divide now
        split=self._splitLayout(u.verticalLayout_13,[(u.horizontalLayout_21,u.line,u.horizontalLayout_7),
                                                      (u.splitter_2,self.refProvenanceLabel)],V,'refSplitter',
                                minimum=[200,120])
        self.keepSplitter(split,[2830,600],
                          'Drag to share the height between the close-up with its settings (above) and the '
                          'reflectivity data (below); kept between sessions')
        u.refSplitter=split
        u.splitter_2.setObjectName('refDataSplitter')      # the .ui's splitter named as the others; still ui.splitter_2
        u.refDataSplitter=u.splitter_2
        self.keepSplitter(u.splitter_2,[651,1403,569],
                          ['Drag to share the width between the reflectivity data lists (left) and the curve '
                           '(right); kept between sessions',
                           'Drag to share the width between the curve (left) and the reference files (right); kept '
                           'between sessions'])
        # MCA: the plots (the sub-tabs) | the controls with the integrals' and the files' lists, those two lists one
        # above the other
        split=self._splitLayout(u.verticalLayout_7,[u.mcaDataListWidget,(u.horizontalLayout_36,u.mcaFileListWidget)],
                                V,'mcaListSplitter',minimum=80)
        self.keepSplitter(split,[1540,1580],
                          'Drag to share the height between the integrals\' list (above) and the files\' list '
                          '(below); kept between sessions')
        u.mcaListSplitter=split
        split=self._splitLayout(u.gridLayout_4,[self.mcaSubTabsHost,u.verticalLayout_7],H,'mcaSplitter',
                                minimum=[300,None])
        self.keepSplitter(split,[1882,747],
                          'Drag to share the width between the plots (left) and the controls with the integrals\' '
                          'and files\' lists (right); kept between sessions')
        u.mcaSplitter=split
        # Plot and 2D_Plot: the plot with its row of controls | the file list with its controls
        for lay,panes,name,default,what in (
                (u.horizontalLayout_50,[u.verticalLayout_16,u.verticalLayout_17],'plotSplitter',[2277,352],'plot'),
                (u.horizontalLayout_44,[u.verticalLayout_15,u.verticalLayout_18],'twodSplitter',[2323,306],
                 '2D plot')):
            split=self._splitLayout(lay,panes,H,name,minimum=[300,None])
            self.keepSplitter(split,default,'Drag to share the width between the %s (left) and the file list with its '
                                            'controls (right); kept between sessions' % what)
            setattr(u,name,split)

    def pilBuildViewHost(self):
        """#465: the Pilatus tab's view. A stack holds the frames' panel (views.image, pyqtgraph), the empty
        start-up page (pilMplWidget), GISAXS's panel, the GID result's page and the wait label; below it the movie bar
        (initPilMovie) and the view's buttons. initRoiPanels puts the ROI close-up beside the host."""
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget
        from views.image import ImagePanel
        mpl=self.ui.pilMplWidget
        host=QWidget()
        host.setObjectName('pilViewHost')
        self._replaceInLayout(mpl,host)
        v=QVBoxLayout(host)
        v.setContentsMargins(0,0,0,0)
        stack=QStackedWidget(host)
        stack.setObjectName('pilStack')
        panel=ImagePanel(stack)
        panel.setObjectName('pilFramesPanel')
        stack.addWidget(panel)
        stack.addWidget(mpl)
        gisaxs=ImagePanel(stack)                # GISAXS (#465 plan 2): its own panel, drawn afresh at every Show
        gisaxs.setObjectName('pilGisaxsPanel')
        stack.addWidget(gisaxs)
        from views.gid_result import GidResultView
        gid=GidResultView(stack)                # the GID patched result (#465 plan 2): the map on its panel, the
        gid.setObjectName('pilGidPage')         # profiles around it, as the owner chose (layout A)
        stack.addWidget(gid)
        wait=QLabel('',stack)                   # the GID patch's progress, as text
        wait.setObjectName('pilWaitLabel')
        wait.setWordWrap(True)
        wait.setAlignment(Qt.AlignCenter)
        f=wait.font()
        if f.pointSizeF()>0:                    # -1 for a font sized in pixels
            f.setPointSizeF(f.pointSizeF()*1.2)
        else:
            f.setPixelSize(int(round(f.pixelSize()*1.2)))
        wait.setFont(f)
        stack.addWidget(wait)
        stack.setCurrentWidget(mpl)
        v.addWidget(stack,1)
        row=QHBoxLayout()
        row.setSpacing(4)
        v.addLayout(row)
        self.pilFrames=panel
        self.pilGisaxs=gisaxs
        self.ui.pilGisaxsPanel=gisaxs
        self.pilGid=gid
        self.ui.pilGidPage=gid
        self.ui.pilGidPanel=gid.panel
        self.ui.pilWaitLabel=wait
        self.ui.pilFramesPanel=panel
        self.ui.pilStack=stack
        self.ui.pilViewHost=host
        self.ui.pilViewButtons=row

    def roiApplySettings(self):
        """The close-ups' Log box from the display settings (log by default, owner F71), and their per s box
        (off by default, #192)."""
        on=bool(self.pilDisplay.get('roi_log',True))
        pers=bool(self.pilDisplay.get('roi_per_s',False))
        for box,value in ((self.ui.pilRoiLogCheckBox,on),(self.ui.refRoiLogCheckBox,on),
                          (self.ui.pilRoiPerSecondCheckBox,pers),(self.ui.refRoiPerSecondCheckBox,pers)):
            box.blockSignals(True)
            box.setChecked(value)
            box.blockSignals(False)
        for panel in (getattr(self,'pilRoi',None),getattr(self,'refRoi',None)):
            if panel is not None:
                panel.per_s=pers

    def roiPerSecondChanged(self,state):
        """#192: both close-ups' numbers per second (raw counts / Seconds), or back to per Monc."""
        self.pilDisplay['roi_per_s']=bool(state)
        self.roiApplySettings()
        self.pilSaveDisplay()
        for panel in (self.pilRoi,self.refRoi):
            if panel.view is not None:
                panel.show(panel.view)

    def roiClearPanels(self):
        """Both close-ups empty (another SPEC file)."""
        if not hasattr(self,'refRoi'):
            return
        self.roiApplySettings()
        self.pilRoi.clear('Select reflectivity frames')
        self.refRoi.clear('Select a Qz')

    def roiLogChanged(self,state):
        on=bool(state)
        self.pilDisplay['roi_log']=on
        self.roiApplySettings()
        self.pilSaveDisplay()
        for panel in (self.pilRoi,self.refRoi):
            if panel.view is not None:
                panel.show(panel.view)

    def pilRoiSettings(self):
        """(slit, background offset in degrees, direction) from the Reflectivity tab's fields, read as Ref
        Patch reads them; or a str saying why there is no ROI."""
        try:
            parts=str(self.ui.refSlitLineEdit.text()).split(',')
            slit=[int(parts[0]),int(parts[1])]
            bg=float(self.ui.refBGOffLineEdit.text())
        except (ValueError,IndexError):
            return 'No ROI: the Reflectivity tab\'s Slit(H,V) must be two whole numbers and BG Offset a number'
        return slit,bg,str(self.ui.refBGDirComboBox.currentText())

    def pilRoiOf(self,i,p,settings):
        """The ROI of frame ``i`` (position ``p`` of the selection) as Ref Patch sums it
        (lss_core.reflectivity.frame_row: the centre found by peakLocate, the low-Qz slit as Ref Patch
        applies it): a dict for the close-up and the outlines, or a str saying why there is none."""
        kind=self.pilFrameKind(i)
        if kind not in display.ROI_KINDS:
            return 'No ROI: a %s frame (the close-up shows reflectivity frames)' % kind
        if isinstance(settings,str):
            return settings
        slit,bg_deg,direction=settings
        det=self._roiDetector
        det.errors=self.pilatus.errors
        try:
            frames=list(self.selectedPilFramesNums)
            first=next(j for j in frames if self.pilScanNum[j]==self.pilScanNum[i])==i
            low=first or self.ui.pilLowQzCorCheckBox.checkState()!=0     # as Ref Patch (P18)
            qz=float(self.pilFileQzs[i])
            geo=self.pilSpotGeometry(i,frames,det)     # #238: a 1M frame's spot found from its scan's frames before it
            row,info=reflectivity.frame_row(det,self.pilData[i],self.pilErrorData[i],self.pilMonc[i],
                                            (self.pilX[i],self.pilY[i]),qz,list(slit),bg_deg,direction,
                                            self.pil_Dist[i],low_qz_slit=low,
                                            tiers=getattr(self,'pilTiers',{}).get(i),**geo)   # #391, as Ref Patch
            if geo:
                direction='V' if direction=='H' else 'H'   # turned with the 1M's frame, as frame_row sums it
            sums=tuple(float(x) for x in det.roiParts['values'])+(float(row[1]),float(row[2]))
            boxes=display.roi_boxes(info['slit'],info['centre'],info['bg'],direction)
            moved=tuple(info['centre'])!=tuple(info['expected'])
            old=display.roi_boxes(info['slit'],info['expected'],info['bg'],direction) if moved else None
        except (ValueError,IndexError,KeyError,TypeError,ZeroDivisionError) as e:
            return 'No ROI on this frame: %s' % e
        image,error=det.imageData,det.errorData
        region=display.roi_region(boxes+(old or []),image.shape,direction)
        if region is None:
            return 'No ROI: the boxes are off the frame'
        soft,hard,_=display.saturation(self.pilData[i],self.pilSeconds(i),header=self.pilHeader(i))
        try:
            beam=display.direct_beam_pixel(float(self.xcenter[p]),float(self.ycenter[p]),float(self.alpha[p]),
                                           float(self.truealpha[p]),float(self.dth[p]),
                                           float(self._pilDistance0[p]))
        except (AttributeError,IndexError,TypeError,ValueError):
            beam=None
        saturated=None if soft is None else (soft,hard)
        cues=display.roi_cues(image,error,boxes,sums,direction,beam,saturated,kind)
        sb=dict(boxes)['signal']
        centres=', '.join('%s %g' % (n,(b[2]+b[3]-1)/2.0 if direction=='H' else (b[0]+b[1]-1)/2.0)
                          for n,b in boxes[1:])
        tip=('Frame by frame as Ref Patch sums it (lss_core.reflectivity.frame_row). Centre found by peakLocate: '
             'column %d, row %d; %s %d, %d%s. Slit typed %d,%d%s, summed %d × %d px (slit − 2, '
             'PHYSICS_ISSUES P12). BG offset %g° = %.1f px typed; the background boxes are centred at %s '
             '(sumROI: int(centre ± offset × (slit − 2)/slit)). Units: counts per Monc, before the absorber and '
             'join factors of Ref Patch.'
             % (info['centre'][0],info['centre'][1],
                ('Pilatus 1M: the spot searched for from the frames before it in its scan (SpotTrack, #238), '
                 'expected at' if 'found' in info else 'SPEC beam position'),info['expected'][0],info['expected'][1],
                ' (dashed boxes)' if moved else '',slit[0],slit[1],
                ', height 5 at 0.02 < Qz < 0.03 (low-Qz slit, as Ref Patch)' if list(info['slit'])!=list(slit) else '',
                sb[3]-sb[2],sb[1]-sb[0],bg_deg,
                info['bg']*(slit[0] if direction=='H' else slit[1]),centres or 'none'))
        rates=display.roi_rates([self.pilData[i]],[self.pilErrorData[i]],[self.pilSeconds(i)],boxes)   # #192
        return {'image':image,'error':error,'region':region,'boxes':boxes,'old':old,'direction':direction,
                'sums':sums,'rates':rates,'cues':cues,'saturated':saturated,'beam':beam,'kind':kind,
                'title':'%s · Qz %.4f' % (self.pilTitle(i),qz),'units':'counts / Monc (as Ref Patch sums)',
                'tip':tip,'cmap':getattr(self,'pilCmap',None),'frame':i}

    def pilSpotGeometry(self,i,frames,det):
        """frame_row's keywords for frame ``i`` (#238): {} on the 100K; on the Pilatus 1M, axis 'columns' and a
        SpotTrack brought up to frame ``i`` through the frames of its scan before it in ``frames`` (the selection,
        in order), as Ref Patch meets them."""
        n=self.pilScanNum[i]
        if (self.specPar.get(n,{}) or {}).get('DetectorModel')!='Pilatus 1M':
            return {}
        track=reflectivity.SpotTrack(self.pil_Wavelength[i],self.pil_Dist[i])
        for j in frames:
            if j==i:
                break
            if self.pilScanNum[j]==n:
                track.follow(det,self.pilData[j],self.pilErrorData[j],self.pilMonc[j],(self.pilX[j],self.pilY[j]),
                             float(self.pilFileQzs[j]))
        return dict(axis='columns',track=track)

    def pilRoiPanelShow(self,roi):
        """The Pilatus tab's close-up for the frame on show (the movie's, or the first tile): shown for
        reflectivity frames, hidden otherwise (the frame keeps the width)."""
        panel=getattr(self,'pilRoi',None)
        if panel is None:
            return
        on=self.pilKind in display.ROI_KINDS and self.pilFramesShown()
        if self.ui.pilRoiPanel.isHidden()==on:
            self.ui.pilRoiPanel.setVisible(on)
        if not on:
            return
        if self.pilMode=='sum':
            panel.clear('"Sum All" is on: the close-up shows single frames, as Ref Patch sums them')
        elif isinstance(roi,dict):
            panel.show(roi)
        else:
            panel.clear(roi or 'No ROI')

    def pilRoiSettingsChanged(self,*args):
        """The ROI fields (or the low-Qz slit) changed: the outlines and the close-up of the frames on show
        follow at once (the Reflectivity tab's are redrawn by refQzListSelectionChanged)."""
        if not self.pilFramesShown() or getattr(self,'pilMode','')=='sum':
            return
        frames=list(self.selectedPilFramesNums)
        shown=list(self.pilShown)
        if not frames or not shown or max(shown)>=len(frames) or len(self.pilExt.x0)!=len(frames):
            return
        disp=self.pilDisplayData(frames)
        self.pilUpdateImages([disp[frames[p]] for p in shown])

    def gioxsDisplay(self):
        if len(self.selectedBgFrameNums)==0 or len(self.selectedPilFramesNums)==0:
            self.messageBox('Warning: No GIOXS data or background selected!!')
        else:
            Dialog=QDialog(self)
            self.uipdgioxs=uic.loadUi(resource('pdgioxs.ui'), Dialog)
            self.uipdgioxs.frameLineEdit.setText(str(len(self.selectedPilFramesNums)))
            self.uipdgioxs.show()
            self.uipdgioxs.closePushButton.clicked.connect(self.pilGioxsClose)
            self.uipdgioxs.runPushButton.clicked.connect(self.pilGioxsRun)
            self.uipdgioxs.savePushButton.clicked.connect(self.pilGioxsSave)
            self.pilGioxsRun()
            
    def pilGioxsClose(self):
        self.uipdgioxs.close()
        
    def pilGioxsSave(self):
        self.saveFileName=QFileDialog.getSaveFileName(caption='Export GIOXS data',directory=self.directory)[0]
        if self.saveFileName=='':   # dialog cancelled: write nothing
            return
        self.saveFileName=self.exportStem(self.saveFileName,('_bg_gio.txt',))
        from lss_core import gioxs as gioxsmod   # #399 part 4: one export for this dialog and the experiment layout
        gioxsmod.save(self.saveFileName,self.gioxsResult)

    def pilGioxsRun(self):
        # #399 part 4: the grouping, the profiles and the subtraction are lss_core.gioxs.reduce's (the same arithmetic
        # as Experiment.gioxs); the dialog keeps its settings, warnings and drawing. The background's profile is taken
        # at the sample frames' geometry, on the same rows (since 2026-12-12; not at the background's own incidence,
        # which a background taken with the sample lowered records as about 0)
        from lss_core import gioxs as gioxsmod
        self.uipdgioxs.plotWidget.canvas.ax.clear()
        aveframe=int(self.uipdgioxs.frameLineEdit.text())
        if aveframe<1:
            aveframe=max(np.abs(aveframe),1)
            self.messageBox('Warning: Average frames should be a positive interger!\n'+str(aveframe)+' is used as ave frames in the calculation')
        avepoint=int(self.uipdgioxs.pointLineEdit.text())
        if avepoint<1:
            avepoint=max(np.abs(avepoint),1)
            self.messageBox('Warning: Average points should be a positive interger!\n'+str(avepoint)+' is used as ave points in the calculation')
        band=[self.xcenter[0]-gioxsmod.HALF_BAND,self.xcenter[0]+gioxsmod.HALF_BAND]
        cen=[self.xcenter[0], self.ycenter[0]]
        nums=self.selectedPilFramesNums
        geometry=gioxsmod.Geometry(self.pilSelected_Wavelength[0],self.pilSelected_Dist[0],self.pilSelected_Alpha[0],
                                   self.pilSelected_TrueAlpha[0],cen)
        # #607 (the owner's b2, 2026-12-20): in the budget error model the profiles' errors carry the monitor term,
        # each frame's and the background image's, as the diffuse cut and the Dynamics track do
        budget=self.errorModel.budget
        terms=[getattr(self,'pilGIOXSTerms',{}).get(i) for i in nums] if budget else None
        bg_terms=getattr(self,'bgMonitorTerms',None) if budget else None
        self.gioxsResult=gioxsmod.reduce([self.pilGIOXSData[i] for i in nums],[self.pilGIOXSErrorData[i] for i in nums],
                                         geometry,self.bgData,self.bgError,band,aveframe=aveframe,
                                         avepoint=avepoint,labels=list(nums),terms=terms,bg_terms=bg_terms)
        self.gioxsdata={i:data for i,(label,data) in enumerate(self.gioxsResult.profiles)}
        self.gioxsname=dict(enumerate(self.gioxsResult.names))
        self.gioxsbgdata=self.gioxsResult.background
        for label,data in self.gioxsResult.profiles:
            V.points(self.uipdgioxs.plotWidget.canvas.ax,data[:,0],data[:,1],data[:,2],k=len(self.uipdgioxs.plotWidget.canvas.ax.containers),joined=True,log=True,label=label)
        V.points(self.uipdgioxs.plotWidget.canvas.ax,self.gioxsbgdata[:,0],self.gioxsbgdata[:,1],self.gioxsbgdata[:,2],k=len(self.uipdgioxs.plotWidget.canvas.ax.containers),joined=True,log=True,label='background')
        V.legend(self.uipdgioxs.plotWidget.canvas.ax)
        self.uipdgioxs.plotWidget.canvas.ax.set_yscale('log')
        self.uipdgioxs.plotWidget.canvas.ax.set_xlabel(r'$Q_z$'+' '+r'$[\AA^{-1}]$')
        self.uipdgioxs.plotWidget.canvas.ax.set_ylabel('Intensity')
        self.uipdgioxs.plotWidget.canvas.ax.set_title('File: '+self.specFileName+' S# '+listText(np.sort(self.selectedScanNums))+'\nbg S# '+listText(np.unique(np.sort(self.selectedBgScanNum))))
        self.uipdgioxs.plotWidget.canvas.draw()
        self.command='GIOXS, singal scans=['+listText(np.sort(self.selectedScanNums))+'], bg scans=['+listText(np.unique(np.sort(self.selectedBgScanNum)))+'], ave_frames='+str(aveframe)+', ave_points='+str(avepoint)
        
    def pilGioxsSub(self, data1, data2): #for Gioxs 1d data substration
        data1x=data1[:,0]
        data1y=data1[:,1]
        data1yerr=data1[:,2]
        data2x=data2[:,0]
        data2y=data2[:,1]
        data2yerr=data2[:,2]
        overlap1=np.where(np.logical_and(data1x<=data2x[-1],data1x>=data2x[0]))
        f=interp1d(data2x,data2y,kind='cubic')
        ferr=interp1d(data2x,data2yerr,kind='cubic')
        data3y=f(data1x[overlap1])
        data3yerr=ferr(data1x[overlap1])
        datanewx=data1x[overlap1]
        datanewy=data1y[overlap1]-data3y
        datanewyerr=np.sqrt(data1yerr[overlap1]**2+data3yerr**2)
        data=np.vstack((datanewx,datanewy,datanewyerr)).T
        #print data
        #print data1x
        #print data2x
        return data
    
    def aveData(self, data, avepoint):
        if avepoint==1:
            return data
        else:
            loop=[divmod(len(data),avepoint)[0],divmod(len(data),avepoint)[1]]
            newdata=np.array([0,0,0])
            for i in range(loop[0]):
                newdata=np.vstack((newdata,np.array([np.average(data[:,0][i*avepoint:(i+1)*avepoint]),np.average(data[:,1][i*avepoint:(i+1)*avepoint]),np.sqrt(np.sum(data[:,2][i*avepoint:(i+1)*avepoint]**2))/avepoint])))
            if loop[1]!=0:
                newdata=np.vstack((newdata,np.array([np.average(data[:,0][loop[0]*avepoint:loop[0]*avepoint+loop[1]]),np.average(data[:,1][loop[0]*avepoint:loop[0]*avepoint+loop[1]]),np.sqrt(np.sum(data[:,2][loop[0]*avepoint:loop[0]*avepoint+loop[1]]**2))/loop[1]])))
            return newdata[1:]
    
    def specExperiment(self):
        """The lss_core Experiment of the open SPEC file as it is now, one for
        the timeline, the burn path and live remakes (#414): read in full
        once, then, when the file changes, brought up to date by reading only
        what it gained (Experiment.refreshed: the same scans, bit for bit, as
        a new reading). Each update is a new object: whoever still holds the
        last one (a burn being measured, a remake) is not disturbed.
        #743 step 4: the reading ahead started when the file was opened (specWarmStart) is taken first, waited for
        if it is still under way; experimentNow then looks at the file as always."""
        self.specWarmTake(wait=True)
        self._specExperiment=experimentNow(self.specFileName,getattr(self,'_specExperiment',None))
        return self._specExperiment[1]

    # #743 step 4: the session's first full reading of the SPEC file (Experiment(spec)) was made by the first
    # reduction that asked for the window's Experiment: on the MCA path, the monitor rule of the first Fit lines or Sum
    # All, on the window's thread. It is now started when the file is opened (specWarmStart: procjob.read_experiment,
    # by procjob.start) and taken over when it is done (specWarmPoll, every SPEC_WARM_POLL_MS); the window goes on
    # meanwhile and never touches the object being built. It runs in a worker process when worker processes are on
    # (a thread's parse shares the window's GIL, and on a real scan it lengthened the window's own work at the
    # opening), else on a thread (procjob.start's fallback, as runInBackground's). The pair pickles back. The pair is
    # experimentNow's own (lss_core.experiment.experiment_now), so specExperiment still brings it up to date (the file
    # stat'ed, what it gained read). A reading ahead whose generation is not the current one (another file opened,
    # the same file opened again, the window closed), whose path is not the open file's, or that finds the window's
    # pair changed since it started (the timeline took one meanwhile) is dropped. None is started when the window
    # already holds a pair of the file (opened again: that pair and its caches are kept and brought up to date, as
    # before) or when the timeline is on show at the opening (its own reading gives the pair). No status-bar line and
    # no backgroundLabels entry: it is not a task of the user's and blocks none.
    SPEC_WARM_POLL_MS=30            # ms between two looks for the reading ahead's result
    SPEC_WARM_LABEL='SPEC file: read ahead'

    def specWarmStart(self):
        """Start reading the open SPEC file's Experiment ahead (procjob.read_experiment): in a worker process of its
        own when worker processes are on (procjob.start takes the spare and starts the next one at once), else on a
        thread; no status-bar line either way. A reading ahead still under way is dropped first. None when the window
        already holds a pair of this file (the file opened again): specExperiment brings that one up to date, its
        caches (the beam fits, the series) kept, as before."""
        self.specWarmDrop()
        spec=os.path.abspath(self.specFileName)
        held=getattr(self,'_specExperiment',None)
        if held is not None and held[0][0]==spec:
            return
        task=procjob.start(procjob.read_experiment,(spec,),label=self.SPEC_WARM_LABEL,
                           progress=progressmod.Progress(self.SPEC_WARM_LABEL,track=False))
        self.specWarm=dict(gen=self.specWarmGen,spec=spec,held=held,task=task)
        timer=getattr(self,'specWarmTimer',None)
        if timer is None:
            timer=self.specWarmTimer=QTimer(self)
            timer.timeout.connect(self.specWarmPoll)
        timer.start(self.SPEC_WARM_POLL_MS)

    def specWarmDrop(self):
        """Drop the reading ahead under way, if any: the generation moves on so that its result is never used, and
        its timer stops. A process still reading is ended (ProcessTask.kill: its watcher thread ends it, the window
        does not wait); a thread ends by itself (a reading cannot be stopped half way)."""
        self.specWarmGen=getattr(self,'specWarmGen',0)+1
        job=getattr(self,'specWarm',None)
        self.specWarm=None
        timer=getattr(self,'specWarmTimer',None)
        if timer is not None:
            try:
                timer.stop()
            except RuntimeError:            # the window is being deleted
                pass
        t=job['task'] if job is not None else None
        if t is not None and not t.done and hasattr(t,'kill'):
            t.kill()

    def specWarmCurrent(self,job):
        """Whether reading ahead ``job`` still belongs to the open file: its generation the current one and its path
        the open file's."""
        name=getattr(self,'specFileName',None)
        return (job.get('gen')==getattr(self,'specWarmGen',None) and bool(name)
                and os.path.abspath(name)==job['spec'])

    def specWarmTake(self,wait=False):
        """The reading ahead's pair made the window's (``_specExperiment``) once it is done, when it is still current
        (specWarmCurrent) and the window's pair is the one it found when it started; else dropped, before any wait.
        ``wait``: when it is current but not done, wait for it (specExperiment: what is left of a reading under way is
        not more than a new reading, plus, in a process, the pair sent back and, without a spare process waiting, the
        process's start; the worker needs nothing from the window's thread). A reading that failed (a process that
        ended without a result too) is dropped and logged; the caller's own reading then says what is wrong, as
        before. True when taken."""
        job=getattr(self,'specWarm',None)
        if job is None:
            return False
        if not self.specWarmCurrent(job) or getattr(self,'_specExperiment',None) is not job['held']:
            self.specWarmDrop()             # stale, or a newer pair held already (the timeline's): never waited for
            return False
        task=job['task']
        if not task.done:
            if not wait:
                return False
            task.wait()
        self.specWarmDrop()
        if task.error is not None:
            self.log.info('the reading ahead of %s failed',job['spec'],exc_info=task.error)
            return False
        self._specExperiment=task.result    # (the wait handles no events: the pair checked above is still held)
        return True

    def specWarmPoll(self):
        """The reading ahead's timer: its result taken once it is done (specWarmTake); the timer stops when none is
        left."""
        job=getattr(self,'specWarm',None)
        if job is None or not self.specWarmCurrent(job):
            self.specWarmDrop()
            return
        if job['task'].done:
            self.specWarmTake()

    # ---- #621: the monitor rule (#601) in every reduction of the window ----

    def monitorDoubt(self):
        """The monitor rule's settings every reduction of the window takes and writes into its recipe (#621): the
        preference 'monitor_doubt' in full (lss_core.preferences.monitor_doubt: the level, the tests and every
        threshold, so a later change of a default cannot change how a saved result remakes; level 0 leaves nothing
        out)."""
        return prefs_store.monitor_doubt(self.prefs)

    def monitorDoubtNotes(self,title,report,once=False):
        """The rule's notes of one reduction (a monitordoubt.Report) in the Messages pane, one message: a warning
        where it left points out, else (the detector kept some) an info; nothing when it has nothing to say.
        ``once``: a message said before is not said again (the burn test redraws its trends often)."""
        notes=report.notes() if report is not None else []
        if not notes:
            return
        text='%s, the monitor rule (Preferences > Monitor doubt, level %d): %s' % (title,report.settings.level,
                                                                                   ' '.join(notes))
        if once:
            said=self.__dict__.setdefault('_monitorDoubtSaid',set())
            if text in said:
                return
            said.add(text)
        self.notify(text,title=title,level='warning' if report.left_out() else 'info')

    def pilGISAXS(self):
        if str(self.ui.gisaxsComboBox.currentText())=='Show GISAXS':
            self.showPilGISAXS()
        elif str(self.ui.gisaxsComboBox.currentText())=='Export GISAXS':
            self.savePilGISAXS()

    def showPilGISAXS(self):
        before=(self.pilGIDshow,self.pilGISAXSshow)
        self.pilGISAXSshow=1
        self.pilGIDshow=0
        if len(self.selectedPilFramesNums)!=1 and self.ui.gixSumCheckBox.checkState()==0:
            # refused: the view on screen stays, and so do its flags, as at the GID patch's refusal (#465 final re-review)
            self.pilGIDshow,self.pilGISAXSshow=before
            self.messageBox('Warning: Please select only one frame or use summed frames')
        else:
            if self.ui.gixSumCheckBox.checkState() != 0:  # if "Sum All" is checked; merge the frames having the same qz
                # per Monc, ΣN/ΣM (owner, 2026-11-23; F91); the raw mean with 'gisaxs_raw_counts'
                self.sumData, self.sumErrData = self.gisaxsData(list(self.selectedPilFramesNums))
            if str(self.ui.pilAxesComboBox.currentText())!='Q':
                # self.disconnect(self.ui.pilAxesComboBox, SIGNAL('currentIndexChanged(int)'), self.update2dPlots)
                self.ui.pilAxesComboBox.currentIndexChanged.disconnect(self.update2dPlots)
                self.ui.pilAxesComboBox.setCurrentIndex(2)
                self.ui.pilAxesComboBox.currentIndexChanged.connect(self.update2dPlots)
            if self.ui.pilSpecCheckBox.checkState() != 0:  # if this CB is checked, use spec value
                if self.checkSameArrays(self.pilSelectedX) == False or self.checkSameArrays(self.pilSelectedY) == False or self.checkSameArrays(self.pilSelected_Dist) == False:
                    self.messageBox('Warning:: The selected frames have different Pilatus parameters; the parameters of the first frames are used here!!')
                # the direct beam's column is (NCOLS - 1) - DBPos, as pilGeometry and the core take it (#676: this line
                # read NCOLS - DBPos, subtracted a list from an int and always failed silently; the box showed that
                # column, one off the one used)
                xmax = np.float64(self.pilatus.NCOLS) - 1                  # the image was flipped left to right
                try:
                    self.ui.pilSDDistLineEdit.setText(str(self.pilSelected_Dist[0]))
                    self.ui.pilDBPosLineEdit.setText(str(int(xmax)-self.pilSelectedX[0]) + ',' + str(self.pilSelectedY[0]))
                    self.distance = np.array(self.pilSelected_Dist)
                    self.xcenter = np.array(xmax - np.asarray(self.pilSelectedX))
                    self.ycenter = np.array(self.pilSelectedY)
                except:
                    pass
            else:  # if this CB is unchecked, use input value
                typed = self.typedPilGeometry()
                if typed is not None:
                    self.distance, self.xcenter, self.ycenter = typed
                else:                                       # the SPEC values, as with the box ticked (#676: the column
                    self.distance = np.array(self.pilSelected_Dist)       # as pilGeometry's, not the failing NCOLS - DBPos)
                    self.xcenter = np.array(np.float64(self.pilatus.NCOLS) - 1 - np.asarray(self.pilSelectedX))
                    self.ycenter = np.array(self.pilSelectedY)
            self.pilShowPage(self.ui.pilGisaxsPanel)
            cmap = str(self.ui.pilCMapComboBox.currentText())
            vmax = float(self.ui.pilMaxLineEdit.text())
            vmin = float(self.ui.pilMinLineEdit.text())
            aspect = str(self.ui.pilAspectComboBox.currentText())
            xlabel = r'$Q_{xy}$' + ' ' + r'$[\AA^{-1}]$'
            ylabel = r'$Q_z$' + ' ' + r'$[\AA^{-1}]$'
            if len(self.selectedPilFramesNums)==1:
                 self.sumData, self.sumErrData = self.gisaxsData([self.selectedPilFramesNums[0]])   # per Monc (owner, 2026-11-23)
            # the map is lss_core.gisaxs's (#399 part 5), one number for this window and the experiment layout; the
            # first frame's geometry; the pinhole box: the horizontal angle takes the distance between S4 & S5 (the
            # pinhole setup) above Det_Th 1 deg, the sample-detector distance below it and with the box unticked
            # (#682, the owner's a2 of 2026-12-20, provisional; gisaxs.horizontal_distance, as Experiment.gisaxs_frame)
            from lss_core import gisaxs as gisaxsmod
            distance = self.distance[0]
            pinhole = self.ui.pilPinholeCheckBox.checkState()!= 0
            if pinhole:
                self.distance = np.array(self.pilSelected_PDist)  # distance between S4 & S5 for pinhole setup
            hdist = gisaxsmod.horizontal_distance(distance, self.pilSelected_PDist[0], self.dth[0], pinhole)
            geometry = gisaxsmod.Geometry(distance, self.xcenter[0], self.ycenter[0], hdist, self.alpha[0],
                                          self.truealpha[0], self.dth[0], self.wavelength[0], self.pilatus.pix_size,
                                          self.pilatus.NCOLS, self.pilatus.NROWS)
            self.pilGisaxsMap = gisaxsmod.qmap(self.sumData, self.sumErrData, geometry)
            self.pilDataBin, self.pilErrorDataBin = self.pilGisaxsMap.data, self.pilGisaxsMap.error
            self.pilXbin, self.pilYbin = self.pilGisaxsMap.qxy, self.pilGisaxsMap.qz
            self.extent = self.pilGisaxsMap.extent
            log = self.ui.pilLogIntCheckBox.checkState() != 0
            P = self.pilGisaxs
            unit = 'counts' if self.gisaxsRawCounts() else display.units(False, self.pilPer())
            P.set_scale(log, *display.safe_limits(vmin, vmax, log), cmap, unit)       # the panel logs the map itself
            P.set_frame(0, self.pilDataBin, self.extent, 'GISAXS')
            P.set_labels(display.screen_label(xlabel), display.screen_label(ylabel))
            P.set_aspect(aspect)
            P.set_interpolation('bicubic' if self.mapInterpolation('map_display') == 'bicubic' else 'nearest',
                                self.mapInterpolation('map_export'))
            P.fit_all()

    def savePilGISAXS(self):
        try:
            self.saveFileName = QFileDialog.getSaveFileName(caption='Export the GISAXS map (the name gets _gisaxs.txt)',
                                                            directory=self.directory)[0]
            if self.saveFileName=='':   # dialog cancelled: write nothing
                return
            self.saveFileName=self.exportStem(self.saveFileName,('_gisaxs.txt',))
            from lss_core import gisaxs as gisaxsmod      # the one export of this window and the experiment layout
            gisaxsmod.save(self.saveFileName,self.pilGisaxsMap)
        except:
            self.messageBox("Warning: No GISAXS data available!")

    def initGIDButtons(self):
        """GID Patch as a button, with the worksheet beside it (owner, 2026-11-23, Q-GID-1, Q-GID-5: GID Patch
        is the common action; the worksheet/options sit next to it). The GID drop-down keeps the rarer actions."""
        lay=self.ui.horizontalLayout_29
        at=lay.indexOf(self.ui.gidComboBox)
        patch=QPushButton('GID Patch',self)
        patch.setObjectName('gidPatchPushButton')
        addendumtip.tip(patch,'Patch the GID levels of the selected scans into a map.','pilatus.gid-patch')
        sheet=QPushButton('Worksheet...',self)
        sheet.setObjectName('gidWorksheetPushButton')
        sheet.setToolTip('The GID patching worksheet: the patch\'s settings (geometry, response, joins), editable, and '
                         'what each join did (F61).')
        lay.insertWidget(at+1,patch)
        lay.insertWidget(at+2,sheet)
        patch.clicked.connect(self.gidPatch)
        sheet.clicked.connect(self.showGIDWorksheet)
        self.gidPatchPushButton,self.gidWorksheetPushButton=patch,sheet
        addendumtip.tip(self.ui.gidComboBox,'More GID actions: patch relax, export, form factor, save to workbook.',
                        'pilatus.gid-menu')

    def gidPatch(self):
        # nothing to patch: say so (the crash sweep found the button raising in pinhole.shared_edges, 2026-11-24)
        frames=getattr(self,'selectedPilFramesNums',None)     # a numpy array: len, never its truth value
        if getattr(self,'det',None)!='Pilatus' or frames is None or len(frames)==0:
            self.notify('Select the GID scans and their frames first (Select All), then GID Patch.',title='GID Patch')
            return
        self.gidRelaxBefore=getattr(self,'pilGIDRelax',0)     # put back if the patch is refused (gidMapSnapshot)
        self.pilGIDRelax=0
        try:
            self.pilGIDpatchData()
        except ValueError as e:     # frames without GID levels (the crash sweep, 2026-11-24): say so, log the detail
            self.log.info('GID Patch refused: %s',e,exc_info=True)
            self.notify('GID Patch: the selected frames hold no GID levels to patch (frames of a GID series are '
                        'needed). Detail in the log.',title='GID Patch')

    def pilGID(self):
        if str(self.ui.gidComboBox.currentText())=='GID Patch Relax':
            self.gidRelaxBefore=getattr(self,'pilGIDRelax',0)
            self.pilGIDRelax=1
            self.pilGIDpatchData()
        elif str(self.ui.gidComboBox.currentText())=='Export GID':
            self.saveGIDData()
        elif str(self.ui.gidComboBox.currentText())=='Form Factor':
            self.setGIDFormFactor()
        elif str(self.ui.gidComboBox.currentText())=='Save to workbook':
            self.saveGIDToWorkbook()
            
    def showGIDWorksheet(self):
        if self.gidWorksheet is None:
            self.gidWorksheet=self.buildGIDWorksheet()
        self.gidWorksheetLimits()
        self.gidWorksheetResults()
        self.dockWindow('worksheet',self.gidWorksheet)

    def buildGIDWorksheet(self):
        """GID patching worksheet (F61): the patch's settings, editable, and
        what each join did. Short labels; the explanations are in tooltips."""
        from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox, QCheckBox,
                                     QLabel, QSpinBox, QDoubleSpinBox, QComboBox, QPushButton, QTableWidget,
                                     QAbstractItemView)
        d=QDialog(self)
        d.setObjectName('gidWorksheetDialog')
        d.setWindowTitle('GID patching worksheet')
        lay=QVBoxLayout(d)
        g=QGroupBox('Settings',d)
        form=QFormLayout(g)
        gp=self.gidParams

        def spin(name,lo,hi,val,tip,dbl=False,key=None):
            w=(QDoubleSpinBox if dbl else QSpinBox)(g)
            w.setObjectName(name)
            w.setRange(lo,hi)
            if dbl:
                w.setDecimals(1)
            w.setValue(val)
            if key:
                addendumtip.tip(w,tip,key)
            else:
                w.setToolTip(tip)
            return w
        nrows,ncols=self.pilShape()
        cols=spin('gidColumnsSpinBox',1,ncols,int(float(self.ui.pilHSlitLineEdit.text() or 3)),
                  'The pixels summed across each frame, centred on the direct-beam column.',key='gid.columns')
        rows=QHBoxLayout()
        rmin=spin('gidRowMinSpinBox',0,4000,gp.row_min,'The first detector row used, the start of the beta range.',
                  key='gid.row-min')
        rmax=spin('gidRowMaxSpinBox',0,4000,self.gidEffectiveParams().row_max,
                  'The last detector row used, the end of the beta range.',key='gid.row-max')
        rows.addWidget(rmin)
        rows.addWidget(rmax)
        qzd=spin('gidQzDecimalsSpinBox',1,6,gp.qz_decimals,'Frames are grouped into Qz levels by their Qz rounded to '
                 'this many decimals.',key='gid.qz-decimals')
        dthd=spin('gidDthDecimalsSpinBox',1,6,gp.dth_decimals,'The detector angle is rounded to this many decimals '
                  'before frames are ordered and joined.',key='gid.dth-decimals')
        area=QCheckBox('Area correction',g)
        area.setObjectName('gidAreaCheckBox')
        area.setChecked(gp.area_correction)
        area.setToolTip('Divide by the fraction of the footprint seen through the detector slits at each detector angle '
                        '(S1, S4, S5 and the distances from the SPEC header).')
        hard=spin('gidHardSlitSpinBox',0,500,gp.hard_slit_offset_mm,'The mm by which hard slits shorten the '
                  'sample-detector distance in the area correction.', dbl=True,key='gid.hard-slit')
        pol=QCheckBox('Polarisation',g)
        pol.setObjectName('gidPolCheckBox')
        pol.setChecked(gp.polarisation)
        pol.setToolTip('Divide by 1 - (sin 2theta cos beta)^2 (horizontally polarised beam).')
        kind=QComboBox(g)
        kind.setObjectName('gidVJoinKindComboBox')
        kind.addItems(['cubic','linear'])
        kind.setCurrentText(gp.vjoin_kind)
        addendumtip.tip(kind,'The interpolation of the beta-integrated profiles when two Qz levels are joined.',
                        'gid.vjoin')
        dist=QLabel('sample-detector',g)
        dist.setObjectName('gidDistanceLabel')
        addendumtip.tip(dist,'The distance that turns columns and rows into angles when the pinhole is off.',
                        'gid.distance-label')
        norm=QComboBox(g)
        norm.setObjectName('gidNormaliseComboBox')
        norm.addItems([gidmod.NORMALISE_LABELS[k] for k in gidmod.NORMALISE])
        norm.setCurrentIndex(gidmod.NORMALISE.index(gp.normalise))
        addendumtip.tip(norm,'How each frame is normalised before patching.','gid.normalise')
        absl=QLabel('not applied',g)
        absl.setObjectName('gidAbsorberLabel')
        addendumtip.tip(absl,'Whether the absorber factor is applied to the frames, which follows Normalise.',
                        'gid.absorber-label')

        def normalise_label():
            absl.setText('not applied' if norm.currentIndex()==0 else 'applied')
        form.addRow('Columns per frame',cols)
        form.addRow('Rows',rows)
        form.addRow('Qz grouping, decimals',qzd)
        form.addRow('Angle rounding, decimals',dthd)
        form.addRow(area,hard)
        form.addRow(pol)
        form.addRow('Vertical join',kind)
        form.addRow('Distance for angles',dist)
        form.addRow('Normalise',norm)
        form.addRow('Absorber factor',absl)
        normalise_label()
        pin=QCheckBox('Pinhole: angle per column',g)
        pin.setObjectName('gidPinholeCheckBox')
        pin.setChecked(gp.pinhole)
        addendumtip.tip(pin,'Gives every pixel its own 2theta and beta through the pinhole S4, and uses all the columns the slits allow.',
                        'gid.pinhole')
        pdist=spin('gidPinholeDistSpinBox',0,2000,gp.pinhole_distance_mm,'The S4 (pinhole) to detector distance in mm; '
                   '0 takes the choice beside it.',dbl=True,key='gid.pinhole-distance')
        dmode=QComboBox(g)
        dmode.setObjectName('gidDistanceComboBox')
        dmode.addItems([gidmod.DISTANCE_WORDS[k] for k in gidmod.DISTANCES])
        dmode.setCurrentIndex(gidmod.DISTANCES.index(gp.distance) if gp.distance in gidmod.DISTANCES else 0)
        addendumtip.tip(dmode,'The S4-detector distance used when none is typed: calibrated per set, or the header value.',
                        'gid.distance-mode')
        resp=QComboBox(g)
        resp.setObjectName('gidResponseComboBox')
        resp.addItems(['fit','beam','physical','physical+fit','none'])
        resp.setCurrentText(gp.response)
        addendumtip.tip(resp,'How the relative sensitivity of the columns is modelled: fit, beam, physical, physical+fit or none.',
                        'gid.response')
        bfw=spin('gidBeamFwhmSpinBox',0,5000,gp.beam_fwhm_um,'Response "physical": the beam\'s vertical FWHM in '
                 'micrometres, e.g. from a half-cut (sh) scan. 0: fitted to the data of each Qz level.',dbl=True)
        bcf=QCheckBox('fit',g)
        bcf.setObjectName('gidBeamCentreFitCheckBox')
        bcf.setChecked(gp.beam_centre_mm is None)
        addendumtip.tip(bcf,'Response "physical": fits the beam centre to the data of each Qz level.',
                        'gid.beam-centre-fit')
        bce=spin('gidBeamCentreSpinBox',-200,200,0.0 if gp.beam_centre_mm is None else gp.beam_centre_mm,
                 'Response "physical": where the beam\'s centre meets the surface, in mm along the beam from the '
                 'sample centre.',dbl=True,key='gid.beam-centre')
        bhw=spin('gidBeamHFwhmSpinBox',0,20,gp.beam_h_fwhm_mm,'Response "physical": the beam\'s horizontal FWHM in mm.',
                 dbl=True,key='gid.beam-hfwhm')
        joins=QCheckBox('Apply join factors',g)
        joins.setObjectName('gidApplyJoinsCheckBox')
        joins.setChecked(gp.apply_joins)
        addendumtip.tip(joins,'Scales the scans of a level and the Qz levels by the factors fitted in their overlaps.',
                        'gid.apply-joins')
        unm=QCheckBox('Join levels without overlap (unscaled)',g)
        unm.setObjectName('gidUnmatchedLevelsCheckBox')
        unm.setChecked(gp.unmatched_levels=='unscaled')
        addendumtip.tip(unm,'Adds a Qz level that shares no beta with the level below, as collected and without a factor.',
                        'gid.unmatched-levels')
        foot=QComboBox(g)
        foot.setObjectName('gidFootprintComboBox')
        foot.addItems(['exact','IDL'])
        foot.setCurrentIndex(0 if gp.footprint=='exact' else 1)
        addendumtip.tip(foot,'Which columns of each frame see the lit strip of sample through the S4 pinhole: exact or IDL.',
                        'gid.footprint')
        trans=QComboBox(g)
        trans.setObjectName('gidTransverseComboBox')
        trans.addItems(['common','all'])
        trans.setCurrentIndex(0 if gp.transverse=='intersection' else 1)
        addendumtip.tip(trans,'The 2theta range of a map joined from several Qz levels: common or all.','gid.transverse')
        minf=spin('gidMinFramesSpinBox',1,50,gp.min_frames,'2theta bins seen by fewer frames than this are left out: '
                  'at the map edges a bin is seen only through the weakest columns of one or two frames.')
        arm=QCheckBox('Arm correction',g)
        arm.setObjectName('gidArmCheckBox')
        arm.setChecked(gp.arm_correction)
        addendumtip.tip(arm,'Adds the path of the raised arm to the vertical distance (pinhole mode).','gid.arm')
        fit=QPushButton('Fit',g)
        fit.setObjectName('gidFitDistancePushButton')
        addendumtip.tip(fit,'Calibrates the S4-detector distance from the peak\'s drift across single frames.',
                        'gid.fit-distance')
        fitl=QLabel('',g)
        fitl.setObjectName('gidFitLabel')
        prow=QHBoxLayout()
        prow.addWidget(dmode)
        prow.addWidget(pdist)
        prow.addWidget(fit)
        prow.addWidget(fitl)
        form.addRow(pin)
        form.addRow('S4-detector (mm)',prow)
        form.addRow('Column response',resp)
        form.addRow('Footprint window',foot)
        brow=QHBoxLayout()
        for w_ in (QLabel('FWHM um',g),bfw,QLabel('centre mm',g),bce,bcf,QLabel('horizontal mm',g),bhw):
            brow.addWidget(w_)
        form.addRow('Beam (physical)',brow)
        form.addRow(joins)
        form.addRow(unm)
        form.addRow('Frames per bin, at least',minf)
        form.addRow('2theta range across levels',trans)
        form.addRow(arm)
        lay.addWidget(g)
        levels=QLabel('',d)
        levels.setObjectName('gidLevelsLabel')
        levels.setToolTip('Qz levels of the last patch: scans, frames, detector-angle range (degrees)')
        lay.addWidget(levels)
        t=QTableWidget(0,7,d)
        t.setObjectName('gidJoinTable')
        t.setHorizontalHeaderLabels(['join','direction','from','to','points','factor','chi2/dof'])
        tips=['Which data were joined: scans of one Qz level side by side (horizontal), or Qz levels (vertical)',
              'horizontal: along 2theta (degrees); vertical: along beta (degrees)',
              'Start of the overlap used for the scale factor (degrees)','End of the overlap (degrees)',
              'Overlap points used in the fit','Scale factor applied to the second part, +/- its fitted error',
              'Scatter of the overlap ratios about the factor; near 1 when the error bars describe it']
        for c,tip in enumerate(tips):
            t.horizontalHeaderItem(c).setToolTip(tip)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lay.addWidget(t)
        buttons=QHBoxLayout()
        live=QCheckBox('Update the map on every change',d)
        live.setObjectName('gidLiveCheckBox')
        live.setChecked(True)
        addendumtip.tip(live,'Patches the selected frames again after every change of a setting.','gid.live')
        timer=QTimer(d)
        timer.setSingleShot(True)
        timer.setInterval(400)
        timer.timeout.connect(self.gidWorksheetPatch)
        again=QPushButton('Patch',d)
        again.setObjectName('gidWorksheetPatchPushButton')   # not the window's GID Patch (gidPatchPushButton)
        again.setToolTip('Patch the selected frames again with these settings')
        reset=QPushButton('Defaults',d)
        reset.setObjectName('gidDefaultsPushButton')
        reset.setToolTip('Back to the values the program always used; the last row the frames\' last (486 on the Pilatus 100K)')
        close=QPushButton('Close',d)
        close.setObjectName('gidClosePushButton')
        buttons.addWidget(live)
        for b in (again,reset,close):
            buttons.addWidget(b)
        lay.addLayout(buttons)

        ready=[False]                               # no live patch while the dialog is being built

        def apply(*_):
            self.ui.pilHSlitLineEdit.setText(str(cols.value()))
            self.gidRowMaxFollows=rmax.value()==self.pilShape()[0]-1      # the frames' last row: keep following them
            self.gidParams=gidmod.GIDParams(columns=cols.value(),row_min=rmin.value(),
                                            row_max=gidmod.ROW_MAX_100K if self.gidRowMaxFollows else rmax.value(),
                                            qz_decimals=qzd.value(),dth_decimals=dthd.value(),
                                            area_correction=area.isChecked(),hard_slit_offset_mm=hard.value(),
                                            polarisation=pol.isChecked(),vjoin_kind=kind.currentText(),
                                            pinhole=pin.isChecked(),pinhole_distance_mm=pdist.value(),
                                            distance=gidmod.DISTANCES[dmode.currentIndex()],
                                            response=resp.currentText(),arm_correction=arm.isChecked(),
                                            min_frames=minf.value(),footprint='exact' if foot.currentIndex()==0 else 'idl',
                                            beam_fwhm_um=bfw.value(),beam_h_fwhm_mm=bhw.value(),apply_joins=joins.isChecked(),
                                            unmatched_levels='unscaled' if unm.isChecked() else 'refuse',
                                            beam_centre_mm=None if bcf.isChecked() else bce.value(),
                                            transverse='intersection' if trans.currentIndex()==0 else 'union',
                                            normalise=gidmod.NORMALISE[norm.currentIndex()])
            normalise_label()
            hard.setEnabled(area.isChecked())
            for w in (pdist,dmode,resp,arm,fit,minf,trans,foot,joins,unm):
                w.setEnabled(pin.isChecked())
            physical=pin.isChecked() and resp.currentText().startswith('physical')
            for w in (bfw,bcf,bhw):
                w.setEnabled(physical)
            bce.setEnabled(physical and not bcf.isChecked())
            if ready[0] and live.isChecked() and getattr(self,'gidLevels',None) and \
                    len(getattr(self,'selectedPilFramesNums',[]))>0:
                timer.start()                       # patch again shortly (one patch for a burst of changes)
            cols.setEnabled(not pin.isChecked())

        def defaults():
            dflt=gidmod.GIDParams.for_detector(self.pilShape())     # the last row: the frames' (486 on the Pilatus 100K)
            for w,v in ((cols,dflt.columns),(rmin,dflt.row_min),(rmax,dflt.row_max),(qzd,dflt.qz_decimals),
                        (dthd,dflt.dth_decimals),(hard,dflt.hard_slit_offset_mm)):
                w.setValue(v)
            area.setChecked(dflt.area_correction)
            pol.setChecked(dflt.polarisation)
            kind.setCurrentText(dflt.vjoin_kind)
            pin.setChecked(dflt.pinhole)
            pdist.setValue(dflt.pinhole_distance_mm)
            dmode.setCurrentIndex(gidmod.DISTANCES.index(dflt.distance))
            resp.setCurrentText(dflt.response)
            arm.setChecked(dflt.arm_correction)
            minf.setValue(dflt.min_frames)
            trans.setCurrentIndex(0)
            foot.setCurrentIndex(0 if dflt.footprint=='exact' else 1)
            bfw.setValue(dflt.beam_fwhm_um)
            bhw.setValue(dflt.beam_h_fwhm_mm)
            bcf.setChecked(dflt.beam_centre_mm is None)
            bce.setValue(0.0)
            joins.setChecked(dflt.apply_joins)
            unm.setChecked(dflt.unmatched_levels=='unscaled')
            norm.setCurrentIndex(gidmod.NORMALISE.index(dflt.normalise))
            apply()

        def fitdist():
            got=self.gidFitPinholeDistance()
            if got:
                r,lvname=got
                fitl.setText('%.1f +/- %.1f%s' % (r.distance_mm,r.error_mm,'' if r.reliable else ' (not used)'))
                fitl.setToolTip('Single frames of the %s level%s: peak at 2theta %.3f deg in %d frames (rows %d-%d), '
                                'frames agree chi2/dof %.2f, drift %.4f deg/deg; at the header value (%.1f mm): '
                                'chi2/dof %.2f, drift %.4f. %s'
                                % (lvname,' (the beam\'s light divided out)' if r.light else '',r.peak_deg,r.frames,
                                   r.rows[0],r.rows[1],r.chi2_dof,r.drift,r.header_mm,r.chi2_dof_header,r.drift_header,
                                   'Filled in above.' if r.reliable else 'Not used: %s.' % r.why))
                if r.reliable:
                    pdist.setValue(round(r.distance_mm,1))
        for w in (cols,rmin,rmax,qzd,dthd,hard):
            w.valueChanged.connect(apply)
        area.toggled.connect(apply)
        pol.toggled.connect(apply)
        kind.currentIndexChanged.connect(apply)
        norm.currentIndexChanged.connect(apply)
        pdist.valueChanged.connect(apply)
        minf.valueChanged.connect(apply)
        trans.currentIndexChanged.connect(apply)
        pin.toggled.connect(apply)
        arm.toggled.connect(apply)
        resp.currentIndexChanged.connect(apply)
        dmode.currentIndexChanged.connect(apply)
        foot.currentIndexChanged.connect(apply)
        for w_ in (bfw,bce,bhw):
            w_.valueChanged.connect(apply)
        bcf.toggled.connect(apply)
        joins.toggled.connect(apply)
        unm.toggled.connect(apply)
        fit.clicked.connect(fitdist)
        apply()
        ready[0]=True
        again.clicked.connect(self.gidWorksheetPatch)
        reset.clicked.connect(defaults)
        close.clicked.connect(d.close)
        d.gidColumnsSpinBox,d.gidRowMinSpinBox,d.gidRowMaxSpinBox=cols,rmin,rmax
        d.gidQzDecimalsSpinBox,d.gidDthDecimalsSpinBox,d.gidAreaCheckBox=qzd,dthd,area
        d.gidHardSlitSpinBox,d.gidPolCheckBox,d.gidVJoinKindComboBox=hard,pol,kind
        d.gidLevelsLabel,d.gidJoinTable=levels,t
        d.gidPinholeCheckBox,d.gidPinholeDistSpinBox,d.gidResponseComboBox,d.gidArmCheckBox=pin,pdist,resp,arm
        d.gidDistanceComboBox=dmode
        d.gidFitDistancePushButton,d.gidFitLabel=fit,fitl
        d.gidTransverseComboBox,d.gidMinFramesSpinBox=trans,minf
        d.gidFootprintComboBox=foot
        d.gidBeamFwhmSpinBox,d.gidBeamCentreSpinBox,d.gidBeamCentreFitCheckBox=bfw,bce,bcf
        d.gidBeamHFwhmSpinBox,d.gidApplyJoinsCheckBox=bhw,joins
        d.gidUnmatchedLevelsCheckBox=unm
        d.gidNormaliseComboBox,d.gidAbsorberLabel=norm,absl
        d.gidLiveCheckBox,d.gidLiveTimer=live,timer
        return d

    def gidWorksheetPatch(self):
        if self.det!='Pilatus' or len(getattr(self,'selectedPilFramesNums',[]))==0:
            self.messageBox('Please select the Pilatus frames of the GID scans first.')
            return
        if self.gidParams.row_min>=self.gidParams.row_max:
            self.messageBox('The first row must be below the last row.')
            return
        self.pilGIDRelax=getattr(self,'pilGIDRelax',0)
        try:
            self.pilGIDpatchData()
        except ValueError as e:     # frames without GID levels, as gidPatch (the crash sweep, 2026-11-24)
            self.log.info('GID worksheet Patch refused: %s',e,exc_info=True)
            self.notify('GID Patch: the selected frames hold no GID levels to patch (frames of a GID series are '
                        'needed). Detail in the log.',title='GID Patch')

    def gidWorksheetResults(self):
        """Fill the worksheet with the last patch's levels and joins."""
        from PyQt5.QtWidgets import QTableWidgetItem
        d=self.gidWorksheet
        if d is None:
            return
        text='; '.join('%s: S %s, %d frames, %.3f-%.3f' % (n,listText(k),f,lo,hi)
                       for n,k,f,lo,hi in self.gidLevels) or 'not patched yet'
        tip=''
        info=(getattr(self,'gidPinholeInfo',None) or [None])[0] if self.gidParams.pinhole else None
        if info and 'two_theta_resolution_deg' in info:
            text+='\n2theta resolution %.3f deg (%.1f columns)' % (info['two_theta_resolution_deg'],
                                                               info['two_theta_resolution_columns'])
            tip=('2theta resolution: the full width of the in-plane angles one column accepts through the S4 '
                 'opening (%.2f mm) and its own pixel, at the direct-beam column (lss_core.pinhole.'
                 'column_acceptance). The map\'s bins are %.4f deg wide, one column; the resolution, not the bin, '
                 'limits how sharp a peak can be.' % (info['s4_mm'],info['step_deg']))
            cons=[lv.get('consistency_chi2') for lv in (getattr(self,'gidPinholeInfo',None) or [])]
            if cons and all(c is not None for c in cons):
                text+='\nframes agree: chi2/dof %s' % ' / '.join('%.2f' % c for c in cons)
                tip+=(' Frames agree: for each Qz level, how well its frames match the map made from them once the '
                      'column response and scan factors are applied (Poisson chi2 per degree of freedom of the '
                      'rows-summed counts of each frame and column; 1 = counting noise only). Lower is better; '
                      'use it to compare responses (lss_core.pinhole.frame_consistency).')
            phys=info.get('physical')
            if phys:
                text+='; beam: centre %.1f mm, vertical FWHM %.0f um%s (response "physical", chi2/dof %.2f)' % (
                    phys['centre_mm'],phys['fwhm_um'],' (fitted)' if phys['fitted'] else '',phys['chi2_dof'])
                tip+=(' Physical response: the beam that best explains the data (or the one typed), with each column\'s '
                      'light from the geometry; x = 0 at the sample centre, positive downstream; along the beam the lit '
                      'strip is FWHM / sin(alpha) = %.1f mm long. Other levels: in the log.' % phys['fwhm_mm'])
            beam=info.get('beam')
            if beam and np.isfinite(beam['centre_mm']):
                text+='; beam on the sample: centre %.1f mm, FWHM %.1f mm (response "beam"%s)' % (
                    beam['centre_mm'],beam['fwhm_mm'],', one light for the set' if beam.get('shared') else '')
                tip+=(' Beam: the response along the beam axis, x = 0 at the sample centre, positive downstream; '
                      'its centre and FWHM are where and how long the lit strip is.'+(
                          ' One light for the set (#500): fitted on every Qz level at once, since all see the same '
                          'beam on the same footprint. Fitted per level, a level of few frames (a scan that '
                          'stopped early) takes its scattering for light, and the join between levels reads '
                          'wrong (by +8 to +32 % on average, on synthetic sets with a level of 4 frames).' if beam.get('shared') else ''))
        dist=(getattr(self,'gidJoinInfo',None) or {}).get('distance') if self.gidParams.pinhole else None
        if dist:
            if dist['source']=='calibrated':
                text+='\nS4-detector %.1f +/- %.1f mm, calibrated on the %s level (header %.1f mm)' % (
                    dist['distance_mm'],dist['error_mm'],dist['level'],dist['header_mm'])
            elif dist['source']=='set':
                text+='\nS4-detector %.1f mm, as typed (header %.1f mm)' % (dist['distance_mm'],dist['header_mm'])
            else:
                text+='\nS4-detector %.1f mm, the header value' % dist['header_mm']
            tip+=(' S4-detector: the distance the map was made at (the worksheet\'s Distance choice). %s'
                  % ('Not calibrated: %s.' % '; '.join('%s: %s' % t for t in dist['tried'])
                     if dist['source']=='header' and dist['tried'] else
                     'Calibrated from %d single frames (chi2/dof %.2f), %s; levels tried before: %s.' % (
                         dist['frames'],dist['chi2_dof'],
                         'the beam\'s light divided out' if dist.get('light') else 'the frames as they are (no beam '
                         'profile on the level)','; '.join('%s: %s' % t for t in dist['tried']) or 'none')
                     if dist['source']=='calibrated' else ''))
        d.gidLevelsLabel.setText(text)
        d.gidLevelsLabel.setToolTip(tip)
        t=d.gidJoinTable
        t.setRowCount(len(self.gidJoinLog))
        for r,j in enumerate(self.gidJoinLog):
            if j.get('unscaled'):
                fac='1 (UNSCALED: no overlap; edge ratio %.3g)' % j.get('edge_ratio',float('nan'))
            else:
                fac='%.4g +/- %.2g%s' % (j['factor'],j['error'],'' if j.get('applied',True) else ' (not applied)')
            vals=[j['label'],j['kind'],'%.3f' % j['x_from'],'%.3f' % j['x_to'],'%d' % j['points'],fac,
                  '%.2f' % j['chi2']]
            for c,v in enumerate(vals):
                t.setItem(r,c,QTableWidgetItem(v))
        t.resizeColumnsToContents()

    def setGIDFormFactor(self):
        Dialog=QDialog(self)                
        self.uipdformfac=uic.loadUi(resource('pdformfac.ui'), Dialog)
        self.uipdformfac.show()
        self.uipdformfac.updatePushButton.clicked.connect(self.updateFormFactor)
        self.uipdformfac.okPushButton.clicked.connect(self.presetFormFactor)
        
    def readFormFactor(self):
        """(r, rxy, rz) from the form-factor dialog, or None after telling the
        user what is wrong. Zero means "not used"."""
        ui=self.uipdformfac
        sph=ui.sphCheckBox.checkState()!=0
        ell=ui.ellCheckBox.checkState()!=0
        if sph and ell:
            self.messageBox('Both "Sphere" and "Ellipsoid" are selected; please uncheck one of them.')
            return None
        try:
            if sph:
                r=float(ui.sphLineEdit.text())
                if not r>0:
                    raise ValueError
                return (r,0,0)
            if ell:
                rxy=float(ui.ellXYLineEdit.text())
                rz=float(ui.ellZLineEdit.text())
                if not (rxy>0 and rz>0):
                    raise ValueError
                return (0,rxy,rz)
        except ValueError:
            self.messageBox('The radius of the '+('sphere' if sph else 'ellipsoid')+' must be a positive number.')
            return None
        return (0,0,0)

    def presetFormFactor(self):
        radii=self.readFormFactor()
        if radii is None:
            return
        self.formfactor_r,self.formfactor_rxy,self.formfactor_rz=radii
        self.uipdformfac.close()

    def updateFormFactor(self):
        if getattr(self,'pilGIDData',None) is None or self.pilGIDshow==0:
            self.messageBox('There is no GID map yet; please do the GID patch first.')
            return
        radii=self.readFormFactor()
        if radii is None:
            return
        self.formfactor_r,self.formfactor_rxy,self.formfactor_rz=radii
        self.pilGIDPlot()

    def pilGIDpatchData(self):
        before=(self.pilGIDshow,self.pilGISAXSshow)     # put back if the patch is refused (the crash sweep, 2026-11-24)
        snap=self.gidMapSnapshot()                      # and the last good map with them (#465 plan 2, review I1)
        if self.pilGIDshow==0:
            # self.disconnect(self.ui.pilAxesComboBox, SIGNAL('currentIndexChanged(int)'), self.update2dPlots)
            self.ui.pilAxesComboBox.currentIndexChanged.disconnect(self.update2dPlots)
            if str(self.ui.pilAxesComboBox.currentText()) not in ('Angles','Q'):   # Pixels or mm (#300): Q
                self.ui.pilAxesComboBox.setCurrentIndex(2)
            self.ui.pilAxesComboBox.currentIndexChanged.connect(self.update2dPlots)
        self.pilGIDshow=1
        self.pilGISAXSshow=0
        # the view on screen stays until the map is drawn on its own page (pilGIDPlot), or comes back as it was if
        # the patch is refused (#465 plan 2: the matplotlib page was cleared here, and a refused patch left it blank)
        self.pilFrames.flush_report()
        gp=self.gidEffectiveParams()
        self.gidJoinLog=[]
        self.gidLevels=[]
        try:
            frames=self.gidPatchFrames()        # #621: less the frames the monitor rule leaves out
        except ValueError as e:     # before any map was made: nothing to draw again; the callers say why
            self.gidPatchRefused(before,snap,str(e),redraw=False)
            raise
        if self.gidNoFramesLeft(frames,before,snap):
            return
        note=gidmod.absorber_note(frames,gp.normalise)
        seen=self.__dict__.setdefault('_gidAbsorberNotes',set())
        if note and note not in seen:                  # owner, 2026-11-29: "for now only warn on mixed settings"
            seen.add(note)
            self.notify('GID Patch: '+note+' (GID patching worksheet > Normalise).',title='GID Patch')
        job=self.gidJobFor(self.selectedPilFramesNums,gp) if gp.pinhole else None
        if job is not None and not job.done:
            self.gidWaitForJob(job)                           # #303: its progress shown until it ends
            if job is not self.gidJobFor(self.selectedPilFramesNums,gp):
                job=None                                      # the selection changed meanwhile: patched here
                try:
                    frames=self.gidPatchFrames()
                except ValueError as e:
                    self.gidPatchRefused(before,snap,str(e),redraw=False)
                    raise
                if self.gidNoFramesLeft(frames,before,snap):
                    return
        try:
            if job is not None and job.result is not None:   # #303: patched in the background already
                r=job.result
                patch,self.gidLevels,self.gidPinholeInfo,self.gidJoinInfo=r['patch'],r['levels'],r['info'],r['joins']
                self.gidJoinLog[:]=r['log']
                self.gidProductsKept=(r['prod_key'],r['prod'])
                self.log.info('GID Patch from the background job (%.1f s there)',job.seconds or 0.0)
            elif gp.pinhole:
                patch,self.gidLevels,self.gidPinholeInfo,self.gidJoinInfo=gidmod.pinhole_patch(frames,gp,log=self.gidJoinLog)
            else:
                self.pilxleft=self.xcenter-(gp.columns-1)/2      # also read by the GID line cuts
                self.pilxright=self.xcenter+(gp.columns-1)/2
                self.absfac=self.absorberModel()
                patch,self.gidLevels=gidmod.legacy_patch(frames,gp,self.pilatus,log=self.gidJoinLog,warn=self.messageBox)
        except gidmod.GIDError as e:
            kept=self.gidPatchRefused(before,snap,str(e))
            self.notify('GID Patch: the new patch was refused: %s.%s' % (str(e).rstrip('.'),kept),title='GID Patch')
            return
        except ValueError as e:
            self.gidPatchRefused(before,snap,str(e),say=True)   # the callers say why (gidPatch, gidWorksheetPatch)
            raise
        self.pilPatchData=patch
        s,rep=self.gidDoubt()                      # #621: the rule the map was made with, for its recipe, and its notes
        self.gidDoubtUsed=s if rep is not None else None
        self.monitorDoubtNotes('GID Patch',rep)
        self.gidPinholeMap=bool(gp.pinhole)        # the map's error parts are the pinhole joins' (#245)
        note=gidmod.seam_note(self.gidJoinInfo) if gp.pinhole else ''
        if note:
            self.notify('GID Patch: '+note+'. The scale across these seams is not checked.',title='GID Patch')
        try:
            self.gidFinishMap()
        except (IndexError,gidmod.GIDError) as e:   # gid.products refuses an empty Q grid with a GIDError (2026-11-24)
            # frames that are not a GID series can give a map whose rows share no Qxy range: its Q grid
            # is empty and gid.products fails (the crash sweep, 2026-11-24). Refused, with the reason.
            self.log.info('GID map not drawn: %s',e,exc_info=True)
            why=('the patched map has no Qxy range common to its rows, so it cannot be shown in Q (frames of a GID '
                 'series are needed; GID Patch Relax fills the corners)')
            kept=self.gidPatchRefused(before,snap,why[0].upper()+why[1:]+'.')
            self.notify('GID Patch: the new patch was refused: %s.%s Detail in the log.' % (why,kept),
                        title='GID Patch')
            return

    # ---- #303: the GID patch computed in the background (the owner, 2026-11-30) ----

    def gidPatchKey(self,frames,gp):
        """What a background patch was started for: the frames (and the arrays read for them), the settings, the
        incidence angle and the wavelength of the first frame."""
        return (tuple((int(i),id(self.pilData.get(i))) for i in self.selectedPilFramesNums),repr(gp),
                float(np.ravel(self.truealpha)[0]),float(np.ravel(self.wavelength)[0]),
                repr(self.monitorDoubt()))        # #621: another rule leaves out other frames

    def gidDoubt(self):
        """#621: (settings, Report) of the monitor rule (#601, the preference's settings) on the selected frames'
        scans, as Experiment.gid(monitor_doubt=) judges them: each scan's Monc against Monp, no detector witness
        yet. (settings, None) where it cannot be judged (said in the log). Judged afresh on each call: a scan's
        Monc and Monp are read from the file held, so it is quick."""
        s=self.monitorDoubt()
        scans=sorted(set(int(self.pilScanNum[i]) for i in self.selectedPilFramesNums))
        try:
            exp=self.specExperiment()
        except Exception:        # noqa: BLE001 (no rule rather than no map)
            self.log.info('GID Patch: the monitor rule not judged',exc_info=True)
            return s,None
        try:
            return s,exp.monitor_doubt(scans,s,witness=None)
        except Exception:        # noqa: BLE001
            self.log.info('GID Patch: the monitor rule not judged',exc_info=True)
            return s,None

    def gidNoFramesLeft(self,frames,before,snap):
        """#621: True, with the patch refused and a message, when the monitor rule left out every selected frame
        (gidPatchFrames empty): no map is made of none."""
        if len(frames) or not len(self.selectedPilFramesNums):
            return False
        self.gidPatchRefused(before,snap,'the monitor rule left out every selected frame',redraw=False)
        rep=self.gidDoubt()[1]
        why='; '.join(rep.notes()) if rep is not None else ''
        self.notify('GID Patch: the monitor rule (Preferences > Monitor doubt) left out every selected frame; no map '
                    'was made.%s' % (' '+why if why else ''),title='GID Patch')
        return True

    def gidPatchFrames(self):
        """#621: gidFrames less the frames whose points the monitor rule leaves out (gidDoubt), as Experiment.gid
        leaves them out; the GID patch and its background job are made of these."""
        frames=self.gidFrames()
        rep=self.gidDoubt()[1]
        gone=set(rep.left_out()) if rep is not None else set()
        if not gone:
            return frames
        return [f for f,i in zip(frames,self.selectedPilFramesNums)
                if (int(self.pilScanNum[i]),int(self.pilFrameNum[i])) not in gone]

    def gidBackgroundStart(self):
        """A patchable GID series selected (pinhole geometry, two Qz levels or more, at most as many as a patch
        takes): its patch, map and regridding to Q start on a background thread (gidbackground.GidPatchJob), so
        that GID Patch shows them at once, or as soon as they are done. Another selection starts another job;
        the old one finishes unseen."""
        if not bool(self.prefs.get('gid_background_patch',True)):
            return
        frames=list(self.selectedPilFramesNums)
        if len(frames)<6:
            return
        qz=sorted(set(round(float(self.pilFileQzs[i]),4) for i in frames))
        if not 2<=len(qz)<=len(gidmod.LEVEL_NAMES):
            return
        gp=self.gidEffectiveParams()
        if not gp.pinhole:
            return                                  # the legacy patch reads the window's detector: in the window only
        try:
            gframes=self.gidPatchFrames()
        except ValueError:
            return
        if not len(gframes):                        # #621: the monitor rule left out every frame
            return
        key=self.gidPatchKey(frames,gp)
        job=getattr(self,'gidJob',None)
        if job is not None and job.key==key:
            return
        import gidbackground
        self.gidJob=gidbackground.GidPatchJob(key,gframes,gp,np.ravel(self.truealpha)[0],np.ravel(self.wavelength)[0])
        self.ui.statusBar.showMessage('GID patch started in the background (%d frames, %d Qz levels)'
                                      % (len(frames),len(qz)),5000)

    def gidJobFor(self,frames,gp):
        """The background job of this selection and these settings, or None."""
        job=getattr(self,'gidJob',None)
        if job is None or getattr(self,'pilGIDRelax',0):
            return None
        return job if job.key==self.gidPatchKey(frames,gp) else None

    def gidWaitForJob(self,job):
        """GID Patch pressed while its background job runs: a label says how far the job is, updated as it
        goes, and the window keeps handling events until the job ends; then GID Patch goes on with its result
        (the callers, the worksheet's Patch among them, read the map when GID Patch returns)."""
        import time as _time
        label=self.ui.pilWaitLabel
        self.pilShowPage(label)
        label.setText('')
        shown=None
        self.gidWaiting=True              # #884: the layout's classic GID page selects nothing meanwhile
        try:
            while not job.done:
                k,n=job.levels_done
                msg=('GID Patch: patching in the background (started when the scans were selected)\n%s%s'
                     % (job.stage,'' if not n else '  ·  %d of %d levels' % (k,n)))
                if msg!=shown:
                    shown=msg
                    label.setText(msg)
                    self.ui.statusBar.showMessage(msg.replace('\n',': '))
                QApplication.processEvents()
                job.wait(0.05)
        finally:
            self.gidWaiting=False
        self.ui.statusBar.clearMessage()

    # what a GID patch overwrites of the map held (the patch, the map, its regridding and profiles, its labels and
    # command): taken before a patch, put back when it is refused (#465 plan 2, review I1)
    GID_MAP_STATE=('pilGIDXAxs','pilGIDYAxs','pilGIDData','pilGIDDataErr','pilPatchData','gidLevels','gidJoinLog',
                   'gidPinholeInfo','gidJoinInfo','gidPinholeMap','gidProductsKept','gidMapRelax','pilxleft',
                   'pilxright','imageMax','imageMin','Zdata','extent','gid_h','gid_v','gid_vc','pilGIDXAxs_Q',
                   'pilGIDYAxs_Q','pilGIDData_Q','pilGIDDataErr_Q','pilGIDErrParts_Q','pilGIDxlabel','pilGIDylabel',
                   'command','absfac')      # absfac: the legacy patch sets it from the Absorber field first

    def gidMapSnapshot(self):
        """The GID map held now, before a patch: every attribute the patch overwrites (GID_MAP_STATE; lists
        copied), the Min/Max boxes and sliders, the Axes box, Relax and the page shown."""
        d=self.__dict__
        ui=self.ui
        return dict(held={k:(list(d[k]) if isinstance(d[k],list) else d[k]) for k in self.GID_MAP_STATE if k in d},
                    texts=(ui.pilMinLineEdit.text(),ui.pilMaxLineEdit.text()),
                    sliders=(ui.pilMinHorizontalSlider.value(),ui.pilMaxHorizontalSlider.value()),
                    axes=ui.pilAxesComboBox.currentIndex(),
                    relax=d.pop('gidRelaxBefore',getattr(self,'pilGIDRelax',0)),   # as before the button set it
                    page=ui.pilStack.currentWidget())

    def gidMapRestore(self,snap):
        """Put back the map held of ``snap`` (gidMapSnapshot): what Export GID, Save to workbook and the worksheet
        read, and the boxes, as they were (the sliders' setValue draws nothing: they act on release)."""
        held=snap['held']
        for k in self.GID_MAP_STATE:
            if k in held:
                setattr(self,k,held[k])
            else:
                self.__dict__.pop(k,None)
        ui=self.ui
        ui.pilMinLineEdit.setText(snap['texts'][0])
        ui.pilMaxLineEdit.setText(snap['texts'][1])
        ui.pilMinHorizontalSlider.setValue(snap['sliders'][0])
        ui.pilMaxHorizontalSlider.setValue(snap['sliders'][1])
        if ui.pilAxesComboBox.currentIndex()!=snap['axes']:       # pilGIDpatchData put Pixels or mm to Q
            ui.pilAxesComboBox.currentIndexChanged.disconnect(self.update2dPlots)
            ui.pilAxesComboBox.setCurrentIndex(snap['axes'])
            ui.pilAxesComboBox.currentIndexChanged.connect(self.update2dPlots)
        self.pilGIDRelax=snap['relax'] if 'gidMapRelax' not in held else held['gidMapRelax']

    def gidPatchRefused(self,before,snap=None,reason='',say=False,redraw=True):
        """A GID patch that stopped: the display comes back as it was shown. It used to leave the GID display
        switched on with no patch, so the next redraw (Log Int, Axes, a frame) raised AttributeError or IndexError
        in pilGIDPlot (the crash sweep, 2026-11-24).

        With ``snap`` (gidMapSnapshot, taken before the patch; #465 plan 2, review I1) the last good map is put
        back whole, so the screen, Save image and Export GID show and write the same map: drawn again when it was
        shown; with no map before, the GID view is cleared with ``reason``. The page shown before comes back from
        the wait label. Returns ' The previous map stays shown.' when it does, else ''; ``say``: that said in a
        message of its own (the callers that raise say why). ``redraw=False``: refused before any map was made
        (the frames hold no GID levels), so the map shown is still the one held and is not drawn again (review
        N2: it was, and its message doubled the caller's)."""
        self.pilGIDshow,self.pilGISAXSshow=before
        note=''
        if snap is not None:
            self.gidMapRestore(snap)
            if snap['held'].get('pilGIDData') is None:
                self.pilGid.clear(reason or 'GID Patch refused')
            elif not redraw:
                pass
            elif self.pilGIDshow and len(getattr(self,'selectedPilFramesNums',[]))!=0:
                try:
                    self.pilGIDPlot()
                    note=' The previous map stays shown.'
                except (IndexError,ValueError,gidmod.GIDError) as e:   # not expected: it was drawn before
                    self.log.info('the previous GID map not drawn again: %s',e,exc_info=True)
                    self.pilGid.clear(reason or 'GID Patch refused')
        if (redraw and not self.pilGIDshow and not self.pilGISAXSshow
                and len(getattr(self,'selectedPilFramesNums',[]))!=0):
            self.updatePilPlotData()
        if self.ui.pilStack.currentWidget() is self.ui.pilWaitLabel:      # review M2: not left on the wait label
            page=None if snap is None else snap['page']
            self.pilShowPage(page if page is not None and page is not self.ui.pilWaitLabel
                             else self.ui.pilGidPage if self.pilGIDshow
                             else self.ui.pilGisaxsPanel if self.pilGISAXSshow else self.ui.pilFramesPanel)
        if say and note:
            self.notify('GID Patch: the new patch was refused.'+note,title='GID Patch')
        return note

    def gidEffectiveParams(self):
        """The worksheet's settings with the H slit field as the column count
        (the field can be typed without the worksheet), and the frames' last
        row as the last row while it is left at its default (486 on the
        Pilatus 100K, so there no change)."""
        import dataclasses
        try:
            cols=float(self.ui.pilHSlitLineEdit.text())
        except ValueError:
            cols=self.gidParams.columns
        gp=dataclasses.replace(self.gidParams,columns=int(cols) if cols==int(cols) else cols)
        if gp.normalise!='monitor' and not self.absFacEnergyCheckBox.isChecked():
            gp=dataclasses.replace(gp,absfac=self.absorberModel())   # a typed factor; with "from E", each scan's energy
        if getattr(self,'gidRowMaxFollows',True) and gp.row_max==gidmod.ROW_MAX_100K:
            gp=dataclasses.replace(gp,row_max=self.pilShape()[0]-1)
        return gp

    def gidWorksheetLimits(self):
        """The worksheet's detector limits from the frames read last: the
        columns at most theirs, the last row theirs while it follows them."""
        d=self.gidWorksheet
        if d is None:
            return
        nrows,ncols=self.pilShape()
        for w,v in ((d.gidColumnsSpinBox,None),(d.gidRowMaxSpinBox,self.gidEffectiveParams().row_max)):
            w.blockSignals(True)        # no live patch for a limit
            if v is None:
                w.setMaximum(ncols)
            else:
                w.setValue(v)
            w.blockSignals(False)

    def gidFrames(self):
        """lss_core.gid.GIDFrame for each selected frame, in selection order."""
        out=[]
        if len(np.atleast_1d(getattr(self,'xcenter',[])))!=len(self.selectedPilFramesNums):
            # the frames' centres come from the drawing; frames selected but never drawn have none yet (found by
            # the sweep's random walk, 2026-12-01: Fit distance on the worksheet before any frame was shown)
            try:
                self.pilGeometry()
            except Exception as e:
                raise ValueError('the frames\' geometry is not known yet (%s); show the frames first' % e)
        bgvar={}
        for j,i in enumerate(self.selectedPilFramesNums):
            scan=self.pilScanNum[i]
            data,error,bg=self.pilData[i],self.pilErrorData[i],{}
            rec=getattr(self,'pilBgScale',{}).get(i)
            if rec is not None:
                # #466: a background frame subtracted. pilData holds the normalised frame minus fac × B; the patch
                # bins counts, so it gets the raw counts (rebuilt from the normalised copy), and kB in those counts
                # with its variance: N − kB, N + k²σ_B² (until #466: the normalised difference, as if counts)
                data,error=normalise.unnormalise_frame(self.pilGIOXSData[i],self.pilGIOXSErrorData[i],rec['monitor'],
                                                       rec['absfac'],rec['absnum'],rec['model'],rec['gain'])
                c=normalise.counts_per_unit(rec['monitor'],rec['absfac'],rec['absnum'],rec['gain'])
                key=id(rec['bg_error'])
                if key not in bgvar:                      # one σ_B² array for all the frames
                    bgvar[key]=np.asarray(rec['bg_error'],float)**2
                bg=dict(background=rec['bg'],background_var=bgvar[key],background_scale=float(rec['fac'])*c)
            out.append(gidmod.GIDFrame(data,error,self.pilMonc[i],self.pil_AbsNum[i],scan,
                                       self.pilFileQzs[i],self.pilAlpha[i],self.pilTrueAlpha[i],self.pil_Dth[i],
                                       self.pil_Wavelength[i],(self.xcenter[j],self.ycenter[j]),self.pil_Dist[i],
                                       self.pil_PDist[i],self.pil_Sh[i],
                                       (self.pil_S1h[i],self.pil_S1v[i],self.pil_S4h[i],self.pil_S5h[i]),
                                       self.specPar.get(scan,{}),**bg))
        return out

    def gidFinishMap(self):
        """Map arrays, colour limits and the plot from self.pilPatchData
        (the end of the GID patch, both geometries)."""
        self.pilGIDXAxs,self.pilGIDYAxs,self.pilGIDData,self.pilGIDDataErr=gidmod.map_arrays(self.pilPatchData)
        self.gidShowMap()

    def gidShowMap(self):
        """Colour limits, the plot and the worksheet's results for the map arrays. The limits follow the new map
        (as before #465 plan 2); the plot is redrawn in place on its page (pilGIDPlot), so a live update keeps the
        user's zoom while the map's extent is the same."""
        self.imageMax=np.nanmax(self.pilGIDData)     # nan-aware: the pinhole 'all' range leaves cells empty
        self.imageMin=np.nanmin(self.pilGIDData[np.nonzero(np.nan_to_num(self.pilGIDData))])
        self.ui.pilMaxLineEdit.setText(str(self.imageMax)) #set the vmax/vmin in the lineedit and slider 
        self.ui.pilMinLineEdit.setText(str(self.imageMin))
        self.ui.pilMaxHorizontalSlider.setValue(int(float(self.ui.pilMaxLineEdit.text())*100/(self.imageMax-self.imageMin)))
        self.ui.pilMinHorizontalSlider.setValue(int(float(self.ui.pilMinLineEdit.text())*100/(self.imageMax-self.imageMin)))
        self.gidMapRelax=getattr(self,'pilGIDRelax',0)     # what this map is regridded with, however it was made
        self.pilGIDPlot()   # go to plot function
        if self.gidWorksheet is not None and self.gidWorksheet.isVisible():
            self.gidWorksheetResults()

    def gidErrorParts(self):
        """The (counting, join, one_count) parts of the map's error (lss_core.gid.error_parts), for a pinhole map whose
        joins are known and match the map on show; None otherwise (the legacy patch, a background-subtracted
        map), and then the integrals add sigma in quadrature as before."""
        if not getattr(self,'gidPinholeMap',False):
            return None
        data=getattr(self,'pilGIDData',None)
        return gidmod.error_parts(getattr(self,'gidJoinInfo',None),None if data is None else np.shape(data))

    def gidProducts(self,axes):
        """What is plotted and saved for the current map in ``axes``
        (lss_core.gid.products).

        The map regridded to Q is kept (G1, docs/gui/image_display.md;
        2026-11-23): regridding was 70-77 % of every redraw of the map, also
        when only the colour map, the scale or the limits changed. The key
        is the map's content (a hash of its four arrays, a few ms) with the
        angle, wavelength and Relax, so a patch, or a live remake that gives
        the same map in new arrays, is regridded only when the map changed.
        The kept arrays are read-only."""
        import gidbackground
        args=(self.pilGIDXAxs,self.pilGIDYAxs,self.pilGIDData,self.pilGIDDataErr)
        relax=getattr(self,'pilGIDRelax',0)!=0
        parts=self.gidErrorParts()                 # #245: the level-join part adds linearly in the integrals
        if axes!='Q':
            return gidmod.products(*args,axes,self.truealpha[0],self.wavelength[0],relax=relax,parts=parts)
        key=gidbackground.products_key(args,parts,self.truealpha[0],self.wavelength[0],relax)   # #303: shared
        kept=getattr(self,'gidProductsKept',None)
        if kept is not None and kept[0]==key:
            return kept[1]
        prod=gidmod.products(*args,axes,self.truealpha[0],self.wavelength[0],relax=relax,parts=parts)
        for v in list(prod.values())+list(prod['vc'].values())+list(prod.get('err_parts',{}).values()):
            if isinstance(v,np.ndarray):
                v.setflags(write=False)
        self.gidProductsKept=(key,prod)
        return prod

    def gidFitPinholeDistance(self):
        """S4 -> detector distance calibrated from single frames as the patch
        calibrates it by default (lss_core.gid.calibrate_frames, #483: the
        patch's settings, the background left out, the beam's light divided
        out, the first Qz level that calibrates reliably): (the level's
        pinhole.DistanceCalibration, the level's name); None on failure."""
        if self.det!='Pilatus' or len(getattr(self,'selectedPilFramesNums',[]))<6:
            self.messageBox('Select the frames of a GID scan (at least 6) first.')
            return None
        try:
            got=gidmod.calibrate_frames(self.gidFrames(),self.gidEffectiveParams())
        except (ValueError,IndexError,KeyError,gidmod.GIDError) as e:   # GIDError: e.g. per photon, no gain (sweep)
            self.messageBox('No distance calibration: %s.' % e)
            return None
        if got.get('calibration') is None:
            self.messageBox('No distance calibration: %s.' % '; '.join('%s: %s' % t for t in got['tried']))
            return None
        return got['calibration'],got['level']

    def calArea(self, areainfo, dth):
        """Footprint fraction (lss_core.gid.cal_area) with the H slit field."""
        return gidmod.cal_area(areainfo,dth,float(self.ui.pilHSlitLineEdit.text()),self.gidParams.hard_slit_offset_mm)

    def pilGIDPlot(self):
        """The GID patched result on its page of the Pilatus stack (#465 plan 2, the owner's layout A): the map
        regridded as before (gidProducts: no number changes) on the page's image panel, the three profiles on the
        canvases around it (views.gid_result). Drawn in place: the zoom is kept while the map's extent is the same
        (a live update, Log Int, the colour map, the limits), and the profiles follow the map's view."""
        axes=str(self.ui.pilAxesComboBox.currentText())
        from views import gid_result
        view=self.pilGid
        if axes not in ('Angles','Q'):
            # the map has only these axes (pilGIDpatchData chose one). Pixels or mm chosen while it is shown: as
            # before #465 plan 2, its page with the profiles as they were and no map (review M1)
            self.pilShowPage(view)
            view.clear_map('The GID map has Angles or Q axes only: choose one in Axes.')
            return
        P=view.panel
        aspect=str(self.ui.pilAspectComboBox.currentText())
        vmax=float(self.ui.pilMaxLineEdit.text())
        vmin=float(self.ui.pilMinLineEdit.text())
        cmap=str(self.ui.pilCMapComboBox.currentText())
        log=self.ui.pilLogIntCheckBox.checkState()!=0
        # #303 (the owner, 2026-11-30: "check all the axes labels for covering the images; use all the screen real
        # estate to show the patched image; try and keep all the plots registered and scaled to each other"): the
        # whole view, the profile beside the map on the map's Qz axis, the one below on its Qxy axis, registered
        # in pixels (views.gid_result.GidResultView.register)
        curves=[]
        if axes=='Angles':
            self.pilGIDxlabel=r'$2\theta$'+' '+r'$[\deg]$'
            self.pilGIDylabel=r'$\beta$'+' '+r'$[\deg]$'
            fint=interp1d(self.pilGIDXAxs[0], self.pilGIDData, kind='linear')   # interpolate the data along x-axis
            newpilGIDXAxis=np.linspace(self.pilGIDXAxs[0][0],self.pilGIDXAxs[0][-1],len(self.pilGIDXAxs[0])*10)
            inter_pilGIDData=fint(newpilGIDXAxis)
            self.Zdata=inter_pilGIDData
            self.extent=[self.pilGIDXAxs[0][0],self.pilGIDXAxs[0][-1],self.pilGIDYAxs[0][0],self.pilGIDYAxs[-1][-1]]
            prod=self.gidProducts('Angles')
            self.gid_h,self.gid_v,self.gid_vc=prod['h'],prod['v'],prod['vc']
        if axes=='Q':
            self.pilGIDxlabel=r'$Q_{xy}$'+' '+r'$[\AA^{-1}]$'
            self.pilGIDylabel=r'$Q_z$'+' '+r'$[\AA^{-1}]$'
            prod=self.gidProducts('Q')
            self.pilGIDXAxs_Q,self.pilGIDYAxs_Q,self.pilGIDData_Q,self.pilGIDDataErr_Q=prod['x'],prod['y'],prod['data'],prod['err']
            self.pilGIDErrParts_Q=prod.get('err_parts')
            self.gid_h,self.gid_v,self.gid_vc=prod['h'],prod['v'],prod['vc']
            fint=interp1d(self.pilGIDXAxs_Q[0], self.pilGIDData_Q, kind='linear')   # interpolate the data along x-axis
            newpilGIDXAxis=np.linspace(self.pilGIDXAxs_Q[0][0],self.pilGIDXAxs_Q[0][-1],len(self.pilGIDXAxs_Q[0])*10)
            inter_pilGIDData_Q=fint(newpilGIDXAxis)
            self.Zdata=inter_pilGIDData_Q
            self.extent=[self.pilGIDXAxs_Q[0][0],self.pilGIDXAxs_Q[0][-1],self.pilGIDYAxs_Q[0][0],self.pilGIDYAxs_Q[-1][-1]]
            # the form factors' minima over the map, white lines (the curves the map's axes drew before #465 plan 2)
            if self.formfactor_r>0:  #for the sphere ff
                qxymin=self.pilGIDXAxs_Q[0][np.where(self.pilGIDXAxs_Q[0]>0)[0][0]]
                qzmin=self.pilGIDYAxs_Q[:,0][np.where(self.pilGIDYAxs_Q[:,0]>0)[0][0]]
                qmin=np.sqrt(qxymin**2+qzmin**2)  # get min q in the 2d plot
                qmax=np.sqrt(self.pilGIDXAxs_Q[0][-1]**2+self.pilGIDYAxs_Q[-1][0]**2) # get max q in the 2d plot
                from sympy import Symbol, solve     # here, not at the top: a faster start (#412)
                x=Symbol('x')
                anmin=solve((x-qmin*self.formfactor_r)*(x**2-8/3)-2,x)
                anmax=solve((x-qmax*self.formfactor_r)*(x**2-8/3)-2,x)
                nmin=anmin[-1]/np.pi-0.5     #get min n based on radius and min q
                nmax=anmax[-1]/np.pi-0.5     #get min n based on radius and min q
                if int(nmin)==int(nmax):
                    self.messageBox('Warning: not form factor minimun in the plot range.')
                for i in range(int(nmin+1),int(nmax+1)):                 # get n range
                    totq=((i+0.5)*np.pi-2/((i+0.5)**2*np.pi**2-8/3))/self.formfactor_r #get total q for n
                    plotqxy=np.linspace(self.pilGIDXAxs_Q[0][0],totq,100)   # get the x-axis for formfactor for ith order
                    plotqz=np.sqrt(totq**2-plotqxy**2)       # get the y-axis for formfactor for ith order
                    curves.append(dict(x=plotqxy,y=plotqz,colour='w'))
            if self.formfactor_rxy>0 and self.formfactor_rz>0: #for ellipsoid ff
                qxymin=self.pilGIDXAxs_Q[0][np.where(self.pilGIDXAxs_Q[0]>0)[0][0]]
                qzmin=self.pilGIDYAxs_Q[:,0][np.where(self.pilGIDYAxs_Q[:,0]>0)[0][0]]
                qmin=np.sqrt(qxymin**2*self.formfactor_rxy**2+qzmin**2*self.formfactor_rz**2) #get min q for ellipsoid
                qmax=np.sqrt(self.pilGIDXAxs_Q[0][-1]**2*self.formfactor_rxy**2+self.pilGIDYAxs_Q[-1][0]**2*self.formfactor_rz**2) #get max q for ellipsoid
                from sympy import Symbol, solve     # here, not at the top (#412)
                x=Symbol('x')
                anmin=solve((x-qmin)*(x**2-8/3)-2,x)
                anmax=solve((x-qmax)*(x**2-8/3)-2,x)
                nmin=anmin[-1]/np.pi-0.5     #get min n based on radius and min q
                nmax=anmax[-1]/np.pi-0.5     #get min n based on radius and min q
                if int(nmin)==int(nmax):
                    self.messageBox('Warning: not form factor minimun in the plot range.')
                for i in range(int(nmin+1),int(nmax+1)):                 # get n range
                    totq=(i+0.5)*np.pi-2/((i+0.5)**2*np.pi**2-8/3) #get total qr for n
                    plotqxy=np.linspace(self.pilGIDXAxs_Q[0][0],totq/self.formfactor_rxy,100)   # get the x-axis for formfactor for ith order
                    plotqz=np.nan_to_num(np.sqrt((totq**2-plotqxy**2*self.formfactor_rxy**2)/self.formfactor_rz**2))       # get the y-axis for formfactor for ith order
                    curves.append(dict(x=plotqxy,y=plotqz,colour='w'))
        labels=gid_result.labels_for(axes)
        self.pilShowPage(view)          # the numbers are made: the map's page (a refused map never shows it)
        # the map: the values (the panel logs them on Log Int), the typed limits made drawable (a negative Min with
        # Log Int blanked the map before), the resampling of the Plotting preferences
        shown=self.mapInterpolation('map_display')
        view.set_interpolation('bicubic' if shown=='bicubic' else 'nearest',self.mapInterpolation('map_export'))
        P.set_scale(log,*display.safe_limits(vmin,vmax,log),cmap,'I (a.u.)',redraw=False)
        P.set_labels(display.screen_label(self.pilGIDxlabel),display.screen_label(self.pilGIDylabel))
        P.set_aspect(aspect)
        P.set_title('%s  S# %s' % (os.path.basename(str(self.specFileName)),listText(np.sort(self.selectedScanNums))))
        P.set_curves(0,curves)
        view.set_map(self.Zdata,self.extent)
        view.set_profiles(self.gid_h,self.gid_v,self.gid_vc,log,labels)
        # the patch as the drop-down's text gave it (Q-GID-5); the workbook keeps it as the last command
        self.command=(('GID Patch Relax' if getattr(self,'pilGIDRelax',0) else 'GID Patch')+', scans=['
                      +listText(np.sort(self.selectedScanNums))+'], sli=['+self.ui.pilHSlitLineEdit.text()+'], /'
                      +self.ui.pilAxesComboBox.currentText())
        self.gidMapDrawn.emit()      # #884: the layout's line-cut band follows the map

    GID_EXPORT_TAGS=('_qxy_gid.txt','_qz_gid.txt','_q2d_gid.txt','_dth_gid.txt','_beta_gid.txt','_agnle2d_gid.txt')

    def gidExportProblem(self):
        """Why Export GID cannot write the map now ('' when it can)."""
        axes=str(self.ui.pilAxesComboBox.currentText())
        if axes not in ('Angles','Q') or getattr(self,'pilGIDData',None) is None:
            return 'Make a GID map first, with the axes in Angles or Q, then save it.'
        return ''

    def saveGIDData(self):
        problem=self.gidExportProblem()
        if problem:
            self.messageBox(problem)
            return
        name=str(QFileDialog.getSaveFileName(
            caption='Export the GID map (the name gets _qxy_gid.txt, _qz_gid.txt, _q2d_gid.txt, or the angle files)',
            directory=self.directory)[0])
        if name=='':   # dialog cancelled: write nothing
            return
        self.saveGIDDataTo(name)

    def saveGIDDataTo(self,name):
        """Export GID's writing, its file name given (#884: the old button asks for it, the Experiment layout's
        File › Export… gives it): the map's files named from ``name``, said, and the script's line. Returns the paths
        written; ValueError when there is no map to write (gidExportProblem)."""
        problem=self.gidExportProblem()
        if problem:
            raise ValueError(problem)
        axes=str(self.ui.pilAxesComboBox.currentText())
        self.saveFileName=self.exportStem(name,self.GID_EXPORT_TAGS)
        prod=self.gidProducts(axes)
        existed=self.existingFiles([self.saveFileName+t for t in self.GID_EXPORT_TAGS])
        note=gidmod.seam_note(getattr(self,'gidJoinInfo',None)) if self.gidEffectiveParams().pinhole else ''
        paths=gidmod.save(self.saveFileName,prod,note=note)
        self.exportNotice(paths,existed)
        self.scriptLine(self.gidScript(self.saveFileName,axes))
        return [p for p in paths if os.path.exists(p)]

    def gidScriptSettings(self):
        """The patch's settings and the names a script must give: those that
        differ from GIDParams()'s, or the last row alone when only it differs
        from what exp.gid takes without params (the frames' last row: the
        100K's 486 typed on a larger detector)."""
        gp=self.gidEffectiveParams()
        return gp,gidmod.script_settings(gp,self.pilShape())

    def gidBackgroundScript(self):
        """#469: (keywords, import line) that give exp.gid the background frames taken out of the GID map's frames
        and how the frames were normalised when they were read (the factor, the absorber factor, the Monc gain,
        the error model of σ_B); None when the frames on show were not read with that background."""
        recs=[getattr(self,'pilBgScale',{}).get(i) for i in self.selectedPilFramesNums]
        pts=getattr(self,'bgPoints',{})
        rows=list(getattr(self,'selectedBgFrameNums',None) or [])
        if not recs or any(r is None for r in recs) or not rows or any(j not in pts for j in rows)                 or getattr(self,'bgSpec',None)!=getattr(self,'specFileName',None):
            return None
        if len({id(r['bg']) for r in recs})!=1 or len({r['fac'] for r in recs})!=1:
            return None
        bg={}
        for j in rows:
            sc,pt=pts[j]
            bg.setdefault(sc,[]).append(pt)
        kw=['background=%r' % {sc:sorted(v) for sc,v in sorted(bg.items())},'background_factor=%r' % float(recs[0]['fac'])]
        head=''
        absfac=recs[0]['absfac']
        if any(int(r['absnum'] or 0) for r in recs) or any(int(getattr(self,'bgAbsNum',{}).get(j) or 0) for j in rows):
            kw.append('absfac=%r' % absfac)
            if isinstance(absfac,absorbers.Foils):
                head='from lss_core import absorbers\n'
        if self.monitorGain:
            kw.append('per_photon=True' if self.monitorPhotons else 'monitor_gain=True')
        else:
            kw.append('monitor_gain=False')
        kw.append(script_kw(recs[0]['model']))
        return kw,head

    def gidScript(self,name,axes):
        """The lss_core call that reproduces the GID map just saved; with a background frame (#469) its
        frames and factor, taken out of the counts as #466 does."""
        bg=None
        if len(self.ui.backgroundListWidget.selectedItems())>0:
            bg=self.gidBackgroundScript()
            if bg is None:
                return '# the background frames of this GID map cannot be named (another SPEC file, or frames not read with them); no script'
        scans=sorted(set(int(self.pilScanNum[i]) for i in self.selectedPilFramesNums))
        points={}
        for n in scans:
            chosen=[int(self.pilFrameNum[i]) for i in self.selectedPilFramesNums if self.pilScanNum[i]==n]
            listed=[int(self.pilFrameNum[i]) for i in range(len(self.pilScanNum)) if self.pilScanNum[i]==n]
            if chosen!=listed:
                points[n]=chosen
        gp=self.gidEffectiveParams()
        more,more_head=[],''
        if bg is not None:
            more+=bg[0]                     # the error model included: σ_B depends on it
            more_head=bg[1]
        elif script_kw(self.errorModel) and not gp.pinhole:
            more.append(script_kw(self.errorModel))
        if self.ui.pilSpecCheckBox.checkState()==0:
            more.append('db_pos=(%r, %r)' % (float(self.xcenter[0]),float(self.ycenter[0])))
        if int(self.ui.pilBPCiteSpinBox.value())!=0:
            more.append('bad_pixel_iterations=%d, bad_pixel_factor=%d' % (int(self.ui.pilBPCiteSpinBox.value()),
                                                                         int(self.ui.pilBPCfacSpinBox.value())))
        if getattr(self,'gidDoubtUsed',None) is not None:   # #621: the monitor rule the map was made with
            more.append('monitor_doubt=%r' % (self.gidDoubtUsed,))
        return gidmod.script(scans,axes,gp,self.pilShape(),relax=bool(getattr(self,'pilGIDRelax',0)),
                             points=points,more=more,more_head=more_head,name=name)

    def sortedScans(self,data, mtype='dth'):  #reture the order of scans from low dth to higt dth, also works for sorting qz in the ref
        if len(data)<2:
            return list(data.keys())
        else:
            #print(data)
            x={}
            sorted_keys=[]
            for keys in data.keys():
                #print(len(data[keys]), data[keys])
                if mtype=='dth':
                    x[keys]=sorted([data[keys][0][0][0],data[keys][-1][0][0]]) #get dth range for each key, i.e., scan number
                else:
                    try:
                        x[keys]=sorted([data[keys][0][0],data[keys][-1][0]])  #get qz range for each key
                    except:
                        self.messageBox('Warning: Scan ' + str(keys) + ' does not have enough points for patching!')
                        return
            #print(x)
            sorted_x=sorted(x.items(), key=lambda t:t[1])  #sort the dth range
            for i in range(len(sorted_x)):
                sorted_keys.append(sorted_x[i][0]) #make an array for keys (scan number) based on the dth range
            return sorted_keys
        

    def format_coord(self,x,y):  # cursor interactive 
        numrows, numcols = self.Zdata.shape
        col = int(np.abs((x-self.extent[0]))*numrows/np.abs((self.extent[1]-self.extent[0])))
        row = int(np.abs((y-self.extent[3]))*numcols/np.abs((self.extent[3]-self.extent[2])))
        if col>=0 and col<numcols and row>=0 and row<numrows:
            z = self.Zdata[row,col]
            return self.xyzformat%(x, y, z)
        else:
            return 'x=%.2f, y=%.2f'%(x, y)
    
    def format_pil_coord(self,x,y):  # cursor interactive 
        numrows, numcols = self.Zdata.shape
        col = int(np.abs((x-self.extent[0]))*numcols/np.abs((self.extent[1]-self.extent[0])))
        row = int(np.abs((y-self.extent[2]))*numrows/np.abs((self.extent[3]-self.extent[2])))
        if col>=0 and col<numcols and row>=0 and row<numrows:
            z = self.Zdata[row,col]
            return self.xyzformat%(x, y, z)
        else:
            return 'x=%.2f, y=%.2f'%(x, y)
    
    def fresnel(self,q,qc):
        return stitching.fresnel(q,qc)
        
    def repeatsLegacy(self):
        """Repeats merged by the legacy mean instead of ΣN/ΣM (preference
        'repeats_legacy_average', for the Reduction options page, F86)."""
        return bool(self.prefs.get('repeats_legacy_average',False))

    def oneDjoin(self,data1, data2, mtype='fac'): #join two 1D data
        return stitching.join(data1,data2,mtype=mtype)

    # ---- F79 (owner; tools man's core, lss_core.fresnel): Qc from the subphase, Qoff proposed ----

    def initFresnelButtons(self):
        """'Subphase ▾' beside Qc; beside Qoff, the box choosing how Qoff is set by itself and the Qz resolution σ_Q
        fitted with it; 'R_F with resolution' beside R/RF, off by default. #864 (owner, 2026-12-21: "get q offset
        as best as we can, along with the resolution of q, don't scale by any bogus factors, and do these things
        without user input. The button for propose offset should only be needed if there are other options for
        that proposition algorithms"): Qoff and σ_Q are fitted for every Ref Patch result and when Qc changes; the
        box holds the other ways, and picking one sets Qoff again at once, so the Propose button went. Qc first:
        a wrong Qc moves Qoff one for one (docs/studies/qoff/summary.md)."""
        from PyQt5.QtWidgets import QToolButton, QMenu, QComboBox, QLabel, QCheckBox
        from lss_core import fresnel
        lay=self._layoutHolding(self.ui.refQcLineEdit)
        qc=QToolButton(self)
        qc.setObjectName('refQcSubphaseToolButton')
        qc.setText('Subphase')
        qc.setPopupMode(QToolButton.InstantPopup)
        addendumtip.tip(qc,'Sets Qc from the tabulated density of the subphase you pick.','ref.subphase')
        menu=QMenu(qc)
        for sp in fresnel.SUBPHASES:
            act=menu.addAction('%s  (Qc %.5f)' % (sp.name,sp.qc))
            slug=sp.name.split('(')[0].strip().lower().replace(' %','').replace(' ','-')   # 'NaCl 1 % (0.17 M)' -> 'nacl-1'
            addendumtip.tip(act,'%s: %.4f g/cm3 at %g C, %.4f e/A3.' % (sp.name,sp.mass_density,
                            sp.temperature_c,sp.rho_e),'ref.subphase-'+slug)
            act.triggered.connect(lambda _=False,v=sp.qc,n=sp.name: self.setRefQc(v,n))
        menu.addSeparator()
        act=menu.addAction('From an electron density...')
        act.triggered.connect(self.refQcFromDensity)
        menu.setToolTipsVisible(True)
        qc.setMenu(menu)
        self.refQcMenu=menu
        mode=QComboBox(self)
        mode.setObjectName('refQoffModeComboBox')
        for key,text in self.REF_QOFF_MODES:
            mode.addItem(text,key)
        mode.setCurrentIndex(max(0,mode.findData(self.refQoffMode())))
        addendumtip.tip(mode,'How Qoff is set by itself; picking a way sets it again now.','ref.qoff-mode')
        mode.activated.connect(lambda i:self.refQoffModeChanged(str(mode.itemData(i))))   # a pick, even the same
        sq=QLabel('\u03c3Q \u2013',self)
        sq.setObjectName('refSigmaQLabel')
        addendumtip.tip(sq,"The Qz resolution (Gaussian sigma, 1/A) fitted with Qoff at this edge, then its median over the run's edges.",'ref.sigma-q')
        rr=QCheckBox('R_F with resolution',self)
        rr.setObjectName('refRrfResolutionCheckBox')
        rr.setChecked(bool(self.prefs.get('rrf_resolution',False)))
        addendumtip.tip(rr,'Divide R/RF by R_F smeared by the fitted Qz resolution.','ref.rrf-resolution')
        rr.toggled.connect(self.refRrfResolutionToggled)
        if lay is not None:
            lay.insertWidget(lay.indexOf(self.ui.refQcLineEdit)+1,qc)
            lay.insertWidget(lay.indexOf(self.ui.refQoffLineEdit)+1,mode)
            lay.insertWidget(lay.indexOf(mode)+1,sq)
        rlay=self._layoutHolding(self.ui.refRRFCheckBox)
        if rlay is not None:
            rlay.insertWidget(rlay.indexOf(self.ui.refRRFCheckBox)+1,rr)
        self.refQcSubphaseToolButton=qc
        self.refQoffModeComboBox,self.refSigmaQLabel,self.refRrfResolutionCheckBox=mode,sq,rr

    def exportSample(self):
        """The sample of the reflectivity on show, from the macro that ran its
        series (#U SeriesMacro of its first scan), or '' (lss_core.naming)."""
        from lss_core import naming
        scans=self.refResultScans()
        par=self.specPar.get(scans[0],{}) if scans else {}
        return naming.sample_from_macro(par.get('SeriesMacro','') if isinstance(par,dict) else '')

    @staticmethod
    def exportStem(name,endings=()):
        """The name an Export adds its own endings to: a typed or proposed
        name given with one of ``endings`` or '.txt' loses it, so that
        'run_flu.txt' does not become 'run_flu.txt_flu.txt' (release push,
        2026-11-26; the reflectivity and burn exports did this already)."""
        name=str(name)
        for end in tuple(endings)+('.txt',):
            if end and name.endswith(end):
                return name[:-len(end)]
        return name

    def exportNotice(self,paths,existed=(),missing=''):
        """Say what an Export wrote (release push, 2026-11-26): the files and
        their folder, those that replaced a file of the same name (the save
        dialog checks only the name typed, not the endings an export adds),
        and ``missing``, a file it could not write. Info level: the status bar
        and the Messages pane."""
        paths=[str(p) for p in paths if p and os.path.exists(str(p))]
        if not paths and not missing:
            return
        text='Exported '
        if paths:
            shown=[os.path.basename(p) for p in paths]
            text+=(', '.join(shown) if len(shown)<=4 else '%s, ... (%d files)' % (', '.join(shown[:3]),len(shown)))
            text+=' to %s' % os.path.dirname(os.path.abspath(paths[0]))
            rep=[os.path.basename(p) for p in paths if p in set(map(str,existed))]
            if rep:
                text+='; replaced the earlier %s' % (', '.join(rep) if len(rep)<=4 else '%d files of those names' % len(rep))
        else:
            text+='nothing'
        if missing:
            text+='. %s' % missing
        self.notify(text+'.',title='Export',level='info')

    @staticmethod
    def existingFiles(paths):
        return {str(p) for p in paths if os.path.exists(str(p))}

    def exportProposal(self):
        """Where the Export dialog opens: the folder of the last Export (else the
        output folder) and the name <SPEC file>_<sample>_S<scans> (F105)."""
        from lss_core import naming
        folder=self.prefs.get('export_folder') or ''
        if not folder or not os.path.isdir(folder):
            folder=self.directory
        return os.path.join(folder,naming.export_base(getattr(self,'specFileName',''),self.refResultScans(),
                                                      self.exportSample()))

    def saveTemData(self):
        fid=open(self.directory+'/temp_ref.txt','w')
        for i in range(len(self.refData)):
            if self.refpatchindex==0:
                fid.write(str(self.normRefData[i,0])+'\t'+str(self.normRefData[i,1])+'\t'+str(self.normRefData[i,2])+'\t'+self.refInfoNew[i]+'\n')
        fid.close()
    
    def clearCutGraph(self):
        self.ui.cutPlotMplWidget.canvas.ax.clear()
        residuals.panel(self.ui.cutPlotMplWidget.canvas.ax,False)
        self.ui.cutPlotMplWidget.canvas.draw()
        
    def lineAreaCut(self):   # the Line/Area cut buttons
        if self.det is None:
            self.messageBox('Please select scan images before making a cut!')
            return
        self.updateCutData()

    def updateCutData(self):
        if self.det=='Pilatus':
            try:
                if self.pilGIDshow==0 and self.pilGISAXSshow==0:
                    self.updatePilCutData()
                else:
                    if self.ui.pilCutDirComboBox.currentIndex()==0 or self.ui.pilCutDirComboBox.currentIndex()==1:
                        self.updatePilGIDCutData()
                    else:
                        self.messageBox('Please use one of Q cuts for GID data')
                        return
            except:
                self.messageBox('Please enter the appropriate integral type and range')
                self.updatePilCutRange()
                return


    def pilShape(self):
        """(rows, columns) of the Pilatus frames read last; the Pilatus 100K's
        before any (lss_core.images.SHAPE_100K: 487, 195)."""
        from lss_core.images import SHAPE_100K
        return (getattr(self.pilatus,'NROWS',SHAPE_100K[0]),getattr(self.pilatus,'NCOLS',SHAPE_100K[1]))

    def updatePilCutRange(self):
        d=self.ui.pilCutDirComboBox.currentIndex()
        if 0<=d<len(cuts.DIRECTIONS):     # the pixel cuts span the detector's rows or columns (lss_core.cuts.default_range)
            # F59: a Q cut of shown frames gets a band about the beam instead of 0:1 or 1:2, which lie off a reflectivity frame
            self.ui.pilIntRangeLineEdit.setText((self.cutBand(d) if d in (0,1) else '') or cuts.default_range(d,self.pilShape()))

    # ---- F97, F59 (owner Q-IMG-12, 2026-11-23; main man's core, lss_core.cuts): the cut's x axis; Q ranges ----

    CUT_AXIS_ITEMS=(('as image',None),('β','beta'),('β − α','beta-alpha'),('Qz','Qz'),('Qxy','Qxy'))
    CUT_AXIS_TIPS={
        None:'The axis of the image (the Axes box): pixels, angles or Q for the pixel cuts; Q for the Q cuts',
        'beta':'The exit angle β from the row: β = δ + arcsin(2 sin α − sin α_i), δ = arctan((r − r0) p / D_S2D). '
               'Vertical cuts (Q V, Pix V)',
        'beta-alpha':'β − α, α from the frame\'s Qz: the specular row sits at 0 even on a tilted sample; for vertical '
                     'cuts (Q V, Pix V)',
        'Qz':'Qz = (2π/λ)(sin β + sin α_i) from the row. Vertical cuts (Q V, Pix V)',
        'Qxy':'Qxy = ±(2π/λ)√(cos²α_i + cos²β − 2 cos α_i cos β cos 2θ), exact, at the β of the band\'s middle row. '
              'Horizontal cuts (Q H, Pix H)'}

    CUT_AXIS_KEYS={'beta-alpha':'pilatus.cut-axis-beta-alpha'}      # the items whose tooltip points at an entry (#719)

    def initCutAxis(self):
        """'x: …' right of the cut direction: the cut's x axis, apart from the
        image's Axes box (F97). The intensities are the cut's own; only the x
        values are converted from its pixels (lss_core.cuts, invariant I41).
        An axis that does not fit the direction is greyed out."""
        from PyQt5.QtWidgets import QComboBox
        box=QComboBox(self)
        box.setObjectName('cutAxisComboBox')
        for k,(text,key) in enumerate(self.CUT_AXIS_ITEMS):
            box.addItem('x: '+text,key)
            tip=self.CUT_AXIS_TIPS[key]
            if key in self.CUT_AXIS_KEYS:       # the long one is an entry's: the short text and its pointer
                tip=addendumtip.text(tip,self.CUT_AXIS_KEYS[key])
            box.setItemData(k,tip,Qt.ToolTipRole)
        addendumtip.tip(box,'The x axis of the cuts of frames: as the image, or β, β − α, Qz or Qxy.','pilatus.cut-axis')
        lay=self._layoutHolding(self.ui.pilCutDirComboBox)
        if lay is not None:
            lay.insertWidget(lay.indexOf(self.ui.pilCutDirComboBox)+1,box)
        self.cutAxisComboBox=box
        self.ui.pilIntRangeLineEdit.setMinimumWidth(self.ui.pilIntRangeLineEdit.fontMetrics().width('-0.004526:0.02453 '))
        self.ui.pilCutDirComboBox.currentIndexChanged.connect(self.cutAxisFits)
        self.cutAxisFits()

    def cutAxisFits(self,*_):
        """Grey out the axes that do not fit the cut direction; back to 'as image' if the one chosen does not."""
        box=getattr(self,'cutAxisComboBox',None)
        if box is None:
            return
        d=self.ui.pilCutDirComboBox.currentIndex()
        for k,(_,key) in enumerate(self.CUT_AXIS_ITEMS):
            item=box.model().item(k)
            if item is not None:
                item.setEnabled(key is None or d in cuts.AXIS_FITS[key])
        key=box.currentData()
        if key is not None and d not in cuts.AXIS_FITS[key]:
            box.setCurrentIndex(0)

    def cutAxes(self):
        """The axes argument of lss_core.cuts.frame_cut: the diffuse axis chosen, or the image's Axes."""
        box=getattr(self,'cutAxisComboBox',None)
        key=box.currentData() if box is not None else None
        if key:
            return key
        axes=str(self.ui.pilAxesComboBox.currentText())
        return 'Pixels' if axes==self.REAL_AXES else axes     # #300: no millimetres in the cuts; pixels

    def cutXLabel(self,d):
        """The cut plot's x label: the Q cuts' x is Q unless a diffuse axis is chosen (frame_cut)."""
        axes=self.cutAxes()
        if d in (0,1) and axes not in cuts.DIFFUSE_AXES:
            axes='Q'
        return cuts.axis_label(d,axes)

    def cutGeometries(self):
        """The geometry of every selected frame, or [] when it is not known (no frame shown)."""
        try:
            return [self.cutGeometry(j) for j in range(len(self.selectedPilFramesNums))]
        except (AttributeError,IndexError,TypeError):
            return []

    def cutHalfWidth(self,d):
        """Half the band of a Q cut, in pixels: half the reflectivity ROI across
        the cut (Slit H,V of the Reflectivity tab; 21,11 by default): its rows
        for a Q H cut (a Qz band: the reflected beam, not the direct beam 2α
        below), its columns for a Q V cut (a Qxy band: the specular rod).
        F59, an assumption recorded in OUTPUT_DECISIONS."""
        try:
            h,v=(int(float(t)) for t in str(self.ui.refSlitLineEdit.text()).split(',')[:2])
        except ValueError:
            h,v=21,11
        return max(1,(v if d==0 else h)//2)

    def cutBand(self,d):
        """'lo:hi' of a Q cut ``cutHalfWidth`` pixels either side of the beam of
        the first selected frame (lss_core.cuts.centred_range; F59), or '' when
        no frame is shown or a GID or GISAXS map is (their Q ranges are the map's)."""
        if self.det!='Pilatus' or getattr(self,'pilGIDshow',0) or getattr(self,'pilGISAXSshow',0):
            return ''
        geos=self.cutGeometries()
        if not geos:
            return ''
        try:
            lo,hi=cuts.centred_range(d,geos[0],self.cutHalfWidth(d))
        except (ValueError,ZeroDivisionError,TypeError):
            return ''
        if not (np.isfinite(lo) and np.isfinite(hi)):
            return ''
        return '%.4g:%.4g' % (lo,hi)

    def cutRangeMisses(self,d,lo,hi):
        """True, with a message, when a Q cut's range lies off the detector on
        every selected frame: it would sum nothing and plot zeros (F59: "nothing
        happens when I try to use Qxy or Qz"). The box then holds a band about
        the beam, for the user to cut again."""
        if d not in (0,1):
            return False
        spans=[]
        for g in self.cutGeometries():
            try:
                spans.append(cuts.covered_range(d,g,self.pilShape()))
            except (ValueError,ZeroDivisionError,TypeError):
                pass
        spans=[s for s in spans if np.all(np.isfinite(s))]
        if not spans:
            return False
        a,b=min(lo,hi),max(lo,hi)
        if any(b>=s[0] and a<=s[1] for s in spans):
            return False
        c0,c1=min(s[0] for s in spans),max(s[1] for s in spans)
        band=self.cutBand(d)
        if band:
            self.ui.pilIntRangeLineEdit.setText(band)
        self.notify('The %s range %g:%g lies off the detector (it covers %.4g to %.4g here), so the cut would sum '
                    'nothing.%s' % ('Qz' if d==0 else 'Qxy',lo,hi,c0,c1,
                                    ' The box now holds a band of %d pixels either side of the beam (%s): cut again.'
                                    % (self.cutHalfWidth(d),band) if band else ''),title='Line/Area Cuts')
        return True

    def updatePilCutData(self):
        self.ui.cutPlotMplWidget.canvas.ax.clear()
        residuals.panel(self.ui.cutPlotMplWidget.canvas.ax,False)   # F74: the new cuts are not fitted yet
        self.selCutPilData={}
        self.selCutPilErrorData={}
        self.cutData={}
        self.cutLabel={}
        self.cutRejection=None          # F40 (#234): the summed cut's stack.Rejection, if any
        try:
            ini=float(str(self.ui.pilIntRangeLineEdit.text()).split(':')[0])
            fin=float(str(self.ui.pilIntRangeLineEdit.text()).split(':')[1])
        except:
            self.messageBox('Please enter the range with the format "min:max"')
            self.updatePilCutRange()
            return
        direction=self.ui.pilCutDirComboBox.currentIndex()
        if self.cutRangeMisses(direction,ini,fin):
            return
        budget=self.errorModel.budget
        self.selCutTerms={}   # budget error model: monitor parts, applied to each cut point's whole sum
        for i in self.selectedPilFramesNums:
            if len(self.ui.backgroundListWidget.selectedItems())==0:
                # frames are counts: normalise by monitor and absorber first, like
                # every other reduction (PHYSICS_ISSUES P23; owner, 2026-11-17)
                self.selCutPilData[i],self.selCutPilErrorData[i]=self.pilFrameNormalised(i)
                if budget:
                    self.selCutTerms[i]=normalise.frame_terms(('',i),self.selCutPilData[i],self.pilMonc[i],self.errorModel)
            else:   # background-subtracted frames are already normalised
                self.selCutPilData[i]=self.pilData[i]
                self.selCutPilErrorData[i]=self.pilErrorData[i]
                if budget:
                    self.selCutTerms[i]=getattr(self,'pilMonitorTerms',{}).get(i)
        if self.ui.gixSumCheckBox.checkState()!=0 and len(self.ui.backgroundListWidget.selectedItems())==0:
            self.noteMixedAbsorbers([self.pil_AbsNum[i] for i in self.selectedPilFramesNums],'The summed cut')
        legacy=self.sumAllLegacy()
        norms=[self.pilNormaliser(i) for i in self.selectedPilFramesNums]
        if budget and self.ui.gixSumCheckBox.checkState()!=0:
            self.selCutTerms[-1]=MonitorTerms()
            for i,wk in zip(self.selectedPilFramesNums,cuts.sum_weights(norms,legacy)):
                if self.selCutTerms.get(i) is not None:
                    self.selCutTerms[-1].extend(self.selCutTerms[i],wk)
        # the cut itself is lss_core.cuts.frame_cut, shared with Experiment.cut
        axes=self.cutAxes()
        if self.ui.gixSumCheckBox.checkState()!=0:
            frames=self.selectedPilFramesNums
            d,e=[self.selCutPilData[i] for i in frames],[self.selCutPilErrorData[i] for i in frames]
            # F91 (owner, 2026-11-23): counts and monitors summed, normalised once (ΣN/ΣM);
            # the legacy mean of the normalised frames when the Reduction options say so
            self.cutRejection=self.pilStackRejection(frames)   # F40 (#234): "Reject outliers"; None with the legacy mean
            if self.cutRejection is not None:
                from lss_core import stack
                self.selCutPilData[-1],self.selCutPilErrorData[-1]=stack.masked_sum(d,e,norms,self.cutRejection.mask)
            else:
                self.selCutPilData[-1],self.selCutPilErrorData[-1]=cuts.mean_frame(d,e) if legacy else cuts.sum_frames(d,e,norms)
            self.cutData[-1]=cuts.frame_cut(self.pilatus,self.selCutPilData[-1],self.selCutPilErrorData[-1],direction,ini,fin,
                                            self.cutGeometry(0),axes=axes,absfac=self.absfac,
                                            absnum=self.pilSelected_AbsNum[0],terms=self.selCutTerms.get(-1))
            self.cutLabel[-1]='summed cuts' if self.cutRejection is None else 'summed cuts, outliers left out'
        else:
            for j,i in enumerate(self.selectedPilFramesNums):
                self.cutData[i]=cuts.frame_cut(self.pilatus,self.selCutPilData[i],self.selCutPilErrorData[i],direction,ini,fin,
                                               self.cutGeometry(j),axes=axes,absfac=self.absfac,
                                               absnum=self.pilSelected_AbsNum[j],terms=self.selCutTerms.get(i))
                self.cutLabel[i]=' '.join(itemLabels(self.ui.imageListWidget.item(i)))
        if self.ui.gixSumCheckBox.checkState()!=0:
            cerr=self.ui.cutErrorbarCheckBox.checkState()!=0
            V.points(self.ui.cutPlotMplWidget.canvas.ax,self.cutData[-1][:,0],self.cutData[-1][:,1],self.cutData[-1][:,2] if cerr else None,k=0,joined=cerr,log=self.ui.cutLogYCheckBox.checkState()!=0,label=self.cutLabel[-1])

        else:
            fact=1
            cerr=self.ui.cutErrorbarCheckBox.checkState()!=0
            for n,i in enumerate(self.selectedPilFramesNums):
                V.points(self.ui.cutPlotMplWidget.canvas.ax,self.cutData[i][:,0],fact*self.cutData[i][:,1],fact*self.cutData[i][:,2] if cerr else None,k=n,joined=True,markers=False,log=self.ui.cutLogYCheckBox.checkState()!=0,label=self.cutLabel[i])
                if self.ui.cutOffsetCheckBox.checkState()!=0:
                    fact=fact*float(self.ui.cutOffsetLineEdit.text())
        self.updateCutPlotData()

    def cutGeometry(self,j):
        """Geometry of the j-th selected frame, as the image display set it."""
        return cuts.Geometry(self.wavelength[j],self.alpha[j],self.truealpha[j],self.dth[j],self.pilSelected_Sh[j],
                             self.distance[j],self.pilSelected_Dist[j],self.xcenter[j],self.ycenter[j])

    def cutScript(self,name):
        """The lss_core call that reproduces the cuts just exported."""
        if len(self.ui.backgroundListWidget.selectedItems())>0:
            return '# these cuts are of background-subtracted frames; scripts cannot do that yet'
        scans=sorted(set(int(self.pilScanNum[i]) for i in self.selectedPilFramesNums))
        points={}
        for n in scans:
            chosen=[int(self.pilFrameNum[i]) for i in self.selectedPilFramesNums if self.pilScanNum[i]==n]
            listed=[int(self.pilFrameNum[i]) for i in range(len(self.pilScanNum)) if self.pilScanNum[i]==n]
            if chosen!=listed:
                points[n]=chosen
        lo,hi=(float(t) for t in str(self.ui.pilIntRangeLineEdit.text()).split(':'))
        axes=self.cutAxes()
        kw=['%r' % cuts.DIRECTIONS[self.ui.pilCutDirComboBox.currentIndex()],'(%r, %r)' % (lo,hi)]
        if axes!='Pixels':
            kw.append('axes=%r' % axes)
        if self.ui.gixSumCheckBox.checkState()!=0:
            kw.append('summed=True')
            if self.sumAllLegacy():
                kw.append("sum_mode='mean'")
            elif getattr(self,'cutRejection',None) is not None:    # F40 (#234): as the cut was made
                kw.append('reject=True')
        if points:
            kw.append('points=%r' % points)
        absfac=self.absorberModel()
        if any(self.pilSelected_AbsNum):
            kw.append('absfac=%r' % absfac)
        if script_kw(self.errorModel):
            kw.append(script_kw(self.errorModel))
        if self.monitorGain:
            kw.append('per_photon=True' if self.monitorPhotons else 'monitor_gain=True')
        else:
            kw.append('monitor_gain=False')     # scripts apply the gain by default since 2026-12-01 (#333)
        if self.ui.pilSpecCheckBox.checkState()==0:
            try:            # typed fields that are not numbers: the redraw took the SPEC values (typedPilGeometry), so
                d=float(self.ui.pilSDDistLineEdit.text())       # the script leaves them out, as exp.cut then does (#792)
                t=self.ui.pilDBPosLineEdit.text().split(',')
                pos=(float(t[0]),float(t[-1]))
            except (ValueError,IndexError):
                d=pos=None
            if d is not None:
                kw.append('distance=%r' % d)
                kw.append('db_pos=(%r, %r)' % pos)
        if self.ui.pilPinholeCheckBox.checkState()==0 and axes in ('Angles','Q'):
            kw.append('pinhole=False')
        if int(self.ui.pilBPCiteSpinBox.value())!=0:
            kw.append('bad_pixel_iterations=%d, bad_pixel_factor=%d' % (int(self.ui.pilBPCiteSpinBox.value()),int(self.ui.pilBPCfacSpinBox.value())))
        head='from lss_core import absorbers\n' if isinstance(absfac,absorbers.Foils) and any(self.pilSelected_AbsNum) else ''
        text=head+'cut = exp.cut(%r, %s)\n' % (scans,', '.join(kw))
        first=itemScan(self.ui.imageListWidget.item(0))
        if self.ui.gixSumCheckBox.checkState()!=0 and first!=min(scans):   # the window names the file after the list's first scan
            text+='cut.summed_label = %r\n' % ('S# %d' % first)
        return text+'cut.save(%r)' % name

    def updatePilGIDCutData(self):
        self.ui.cutPlotMplWidget.canvas.ax.clear()
        residuals.panel(self.ui.cutPlotMplWidget.canvas.ax,False)
        try:
            start=float(self.ui.pilIntRangeLineEdit.text().split(':')[0])
            end=float(self.ui.pilIntRangeLineEdit.text().split(':')[1])
        except:
            self.messageBox('Please enter the range with the format "min:max"')
            self.updatePilCutRange()
            return
        self.gidCutKind=None              # #498: ('H', Qz from, Qz to) of an in-plane cut of the map, else None
        # if str(self.ui.pilAxesComboBox.currentText())=='Angles':
        #     if str(self.ui.pilCutDirComboBox.currentText())=='H Cut':
        #         ini=np.where(self.pilGIDYAxs[:,0]>=start)[0][0]
        #         fin=np.where(self.pilGIDYAxs[:,0]<=end)[0][-1]
        #         xaxis=self.pilGIDXAxs[0,:]
        #         self.cutData=np.vstack((xaxis,np.sum(self.pilGIDData[ini:fin,:],axis=0),np.sqrt(np.sum(self.pilGIDDataErr[ini:fin,:]**2,axis=0)))).transpose()
        #     elif str(self.ui.pilCutDirComboBox.currentText())=='V Cut':
        #         ini=np.where(self.pilGIDXAxs[0,:]>=start)[0][0]
        #         fin=np.where(self.pilGIDXAxs[0,:]<=end)[0][-1]
        #         xaxis=self.pilGIDYAxs[:,0]
        #         self.cutData=np.vstack((xaxis,np.sum(self.pilGIDData[:,ini:fin],axis=1),np.sqrt(np.sum(self.pilGIDDataErr[:,ini:fin]**2,axis=1)))).transpose()
        # elif str(self.ui.pilAxesComboBox.currentText())=='Q':
        if self.pilGISAXSshow==0:
            k=self.ui.pilCutDirComboBox.currentIndex()
            if k in (0,1):                  # #598: the core's arithmetic (lss_core.gid.cut_map), as GIDResult.cut's
                try:                        # #245: the level-join part adds linearly; #448: one count per faint cut
                    self.cutData=gidmod.cut_map(self.pilGIDXAxs_Q,self.pilGIDYAxs_Q,self.pilGIDData_Q,
                                                self.pilGIDDataErr_Q,getattr(self,'pilGIDErrParts_Q',None),
                                                'H' if k==0 else 'V',(start,end))
                except ValueError as e:     # a band outside the map: said, where the copy here raised IndexError
                    self.messageBox(str(e))
                    self.updatePilCutRange()    # the range box reset, as updateCutData did on that IndexError
                    return
                if k==0:
                    self.gidCutKind=('H',start,end)
        else:
            from lss_core import gisaxs as gisaxsmod      # the GISAXS view's cuts, moved (#399 part 5), both band ends included
            m=self.pilGisaxsMap                            # the map this cut was asked of
            if not m.ready:                                # #684: the first cut builds the regridding weights, in a worker
                try:
                    built=self.runInBackground('GISAXS cut weights',lambda progress,m:m.prepare(progress),m)
                except progressmod.Cancelled:
                    return
                except ValueError as e:                    # a map not made by qmap, as the cut would have said
                    self.messageBox(str(e))
                    return
                if built is statusprogress.BUSY:
                    return
                if self.pilGisaxsMap is not m:             # another map was shown while the weights were built
                    return
            try:
                if self.ui.pilCutDirComboBox.currentIndex()==0:
                    self.cutData=gisaxsmod.cut(m,'H',(start,end))
                elif self.ui.pilCutDirComboBox.currentIndex()==1:
                    self.cutData=gisaxsmod.cut(m,'V',(start,end))
            except ValueError as e:         # a band holding no bin (between two neighbours, or reversed)
                self.messageBox(str(e))
                return
        cerr=self.ui.cutErrorbarCheckBox.checkState()!=0
        V.points(self.ui.cutPlotMplWidget.canvas.ax,self.cutData[:,0],self.cutData[:,1],self.cutData[:,2] if cerr else None,colour_='b',joined=True,markers=False,log=self.ui.cutLogYCheckBox.checkState()!=0,label='GID Cut')
        self.updateCutPlotData()
    
    def setupCutFit(self):
        """"Fit peaks" and "Fit options..." beside the line-cut plot (owner,
        2026-11-21): every plotted cut fitted automatically (lss_core.fitcore.peaks)."""
        self.peakFitOptions=peaks.options_from_dict(self.prefs.get('peak_fit'))     # kept between sessions
        self.mcaFitOptions,note=self.mcaFitOptionsFromSaved(self.prefs.get('mca_fit'),
                                                            peaks.FitOptions(background='quadratic',n_peaks=1))
        self.mcaPreset,self.mcaPresetBase=self.mcaPresetInitial()        # #636: the options are a preset's
        self.mcaFitOptions=dataclasses.replace(self.mcaFitOptions,**mcapresets.to_legacy(self.mcaPreset)[0])
        self.mcaFitSetupRefresh()          # #738: the Fit setup sub-tab shows it, where it is built already
        if note:                # keV from here on; the preference is saved marked at the dialog's next change
            self.log.info('Preferences: %s' % note)
        self.cutFitResults=[]
        self.cutFitArtists=[]
        self.cutFitDialog=None
        self.mcaLineFits=None
        self.mcaXeRayFits=None
        b=QPushButton('Fit peaks',self)
        b.setObjectName('cutFitPushButton')
        addendumtip.tip(b,'Finds and fits the peaks of every plotted cut at once.','cuts.fit')
        o=QPushButton('Fit options...',self)
        o.setObjectName('cutFitOptionsPushButton')
        addendumtip.tip(o,'Opens the options of the peak fit: shape, background, number of peaks, range and sensitivity.',
                        'cuts.fit-options')
        self.ui.horizontalLayout_18.addWidget(b)
        self.ui.horizontalLayout_18.addWidget(o)
        b.clicked.connect(self.fitCuts)
        o.clicked.connect(self.showCutFitOptions)
        self.cutFitPushButton,self.cutFitOptionsPushButton=b,o
        # MCA: the lines of a series of spectra (lss_core.fitcore.peaks.fit_series; F22a)
        fl=QPushButton('Fit lines',self)
        fl.setObjectName('mcaFitLinesPushButton')
        addendumtip.tip(fl,'Fits the line of all selected spectra two ways, in the Range field\'s window: the reader\'s '
                           'fit and XeRay.','mca.fit-lines')
        fo=QPushButton('Fit options...',self)
        fo.setObjectName('mcaFitOptionsPushButton')
        addendumtip.tip(fo,'Shows the Fit setup sub-tab, where every choice of "Fit lines" is.','mca.fit-setup')
        self.ui.horizontalLayout_37.addWidget(fl)
        self.ui.horizontalLayout_37.addWidget(fo)
        fl.clicked.connect(self.mcaFitAction)
        self.mcaFitLinesPushButton=fl
        self.applyMcaFitMode()
        fo.clicked.connect(self.showMcaFitOptions)
        self.mcaFitLinesPushButton,self.mcaFitOptionsPushButton=fl,fo
        # one-click Save into the SPEC file's workbook beside every Export (owner, 2026-11-21)
        self.saveButtons={}
        for name,export,handler in (('spec',self.ui.spExportPushButton,self.saveSpecToWorkbook),
                                    ('ref',self.ui.refExportPushButton,self.saveRefToWorkbook),
                                    ('cut',self.ui.cutExportPushButton,self.saveCutsToWorkbook),
                                    ('mca',self.ui.mcaExportIntPushButton,self.saveMcaToWorkbook),
                                    ('mcaSpectra',self.ui.mcaExportPushButton,self.saveMcaSpectraToWorkbook),   # F95 B9
                                    ('plot',self.ui.savegraPushButton,self.savePlotToWorkbook)):
            self.saveButtons[name]=self.addSaveButton(export,handler,name,{'spec':'specplot.save','ref':'ref.save',
                                                                      'cut':'cuts.save','plot':'plot.save-workbook',
                                                                      'mca':'mca.save','mcaSpectra':'mca.spectra-save'}[name])
        self.setupRefCovarianceBox()
        self.setupMcaLineMarkers()
        self.setupMcaElementsRow()
        self.setupMcaLayout()

    def setupMcaLineMarkers(self):
        """#170: the MCA tab's "Lines" choice, after the legend's place:
        where an element's lines, their Si escapes and the elastic and Compton
        lines fall on the spectrum. Display only, none by default."""
        from PyQt5.QtWidgets import QComboBox
        from lss_core.fitcore import xrf_lines
        box=QComboBox(self)
        box.setObjectName('mcaLinesComboBox')
        box.addItem('No lines','')
        box.addItem('Scatter only','scatter')
        for name in xrf_lines.elements():
            box.addItem(name,name)
        addendumtip.tip(box,'Marks where an element\'s lines and the scatter fall on the spectrum; display only.',
                        'mca.lines')
        self.ui.horizontalLayout_34.insertWidget(2,box)
        box.currentIndexChanged.connect(lambda _i: self.redrawMcaLineMarkers())
        self.mcaLinesComboBox=box

    def mcaBeamEnergy(self,nums=None):
        """The beam energy (keV) for the MCA line markers and for Fit lines (#459: the detector's width
        measured from the run's elastic peak), and where it was read: the first of ``nums`` (default: the
        selected spectra) with an #Energy, else its scan's wavelength; (None, '') when neither is known. Where that
        #Energy and its scan's wavelength disagree, the spectrum's scatter peak decides (fitlines.beam_of, #658: a
        stale #Energy in some files; in an energy scan, whose #Energy moves, the #Energy)."""
        sel=list(nums if nums is not None else (getattr(self,'selectedMcaScanNums',[]) or []))
        par=getattr(self,'mcaPar',{})
        sof=getattr(self,'mcaScanOf',{})
        data=getattr(self,'mcaData',{})

        def parts(k):
            n=sel[k]
            ok=isinstance(data.get(n),dict) and isinstance(par.get(n),dict)
            return [fitlines.spectrum_part(data[n],par[n])] if ok else []
        moves={s:fitlines.energy_moves([p.get('Energy') for n,p in par.items() if sof.get(n)==s and isinstance(p,dict)])
               for s in {sof.get(i) for i in sel}}
        return fitlines.beam_energy([par.get(i,{}).get('Energy') if isinstance(par.get(i),dict) else None for i in sel],
                                    self.mcaWavelengths(sel,with_scans=True),parts,
                                    [moves.get(sof.get(i),False) for i in sel])

    def mcaWavelengths(self,nums,with_scans=False):
        """The SPEC ``#W`` wavelength (Å, or None) of each spectrum's scan, as (scan, Å) pairs ``with_scans``."""
        sof=getattr(self,'mcaScanOf',{})
        wl=[self.specPar.get(sof.get(i),{}).get('Wavelength') for i in nums]
        return [(sof.get(i),w) for i,w in zip(nums,wl)] if with_scans else wl

    @staticmethod
    def mcaRunWidthWhy(meas,beam,energies):
        """Why Fit lines did not measure the detector's width from the run (#459), in the window's words (moved to
        lss_core.fitlines, #399)."""
        return fitlines.run_width_why(meas,beam,energies)

    def drawMcaLineMarkers(self):
        """#170: the markers the Lines choice asks for, on the spectra panel, which places their labels and hides the
        ones that would overlap at every zoom (#475). Returns them."""
        from lss_core.fitcore import xrf_lines
        box=getattr(self,'mcaLinesComboBox',None)
        choice=box.currentData() if box is not None else ''
        marks=[]
        if choice:
            beam,src=self.mcaBeamEnergy()
            marks=xrf_lines.markers(None if choice=='scatter' else choice,beam,beam_from=src)
            k=self.mcaTabScale()                       # keV lines on the tab's eV axis
            marks=[dict(m,energy=m['energy']*k) for m in marks]
        self.mcaSpectra.set_markers(marks)
        return marks

    def redrawMcaLineMarkers(self):
        self.drawMcaLineMarkers()       # the panel draws them itself (#475)

    def cutCurves(self):
        """The plotted cuts as (label, x, y, sigma, scale): scale is the
        offset factor they are drawn with."""
        cd=getattr(self,'cutData',None)
        if cd is None or (isinstance(cd,dict) and not cd):
            return []
        if isinstance(cd,dict):
            if -1 in cd:
                keys=[-1]
            else:
                keys=[i for i in getattr(self,'selectedPilFramesNums',[]) if i in cd]
            out,fact=[],1.0
            for i in keys:
                c=np.asarray(cd[i],float)
                out.append((self.cutLabel.get(i,str(i)),c[:,0],c[:,1],c[:,2],fact))
                if i!=-1 and self.ui.cutOffsetCheckBox.checkState()!=0:
                    try:
                        fact*=float(self.ui.cutOffsetLineEdit.text())
                    except ValueError:
                        pass
            return out
        c=np.asarray(cd,float)
        return [('GID cut',c[:,0],c[:,1],c[:,2],1.0)] if c.ndim==2 and c.shape[1]>=3 else []

    # ---- F80, F105 (owner, 2026-11-23): comparing the reduced curves saved in the workbook ----

    def initCompareTab(self):
        """The Compare tab, just left of Timeline (which stays furthest right):
        the saved reflectivities of this SPEC file's workbook, overlaid, with
        their ratios; it follows the workbook as reductions are saved."""
        from comparetab import CompareTab
        tab=CompareTab(self.ui.PlotWidget)
        self.keepSplitter(tab.splitter,[300,1000],'Drag to share the width between the saved curves (left) and the '
                                                  'plot (right); kept between sessions',least=120)
        self.compareTab=tab
        self.compareKey=None
        k=self.ui.PlotWidget.indexOf(getattr(self,'timelineTab',None)) if getattr(self,'timelineTab',None) else -1
        if k>=0:
            self.ui.PlotWidget.insertTab(k,tab,'Compare')
        else:
            self.ui.PlotWidget.addTab(tab,'Compare')
        addendumtip.tab_tip(self.ui.PlotWidget,tab,'Compare the reflectivities saved in this SPEC file\'s workbook: '
                            'overlaid, with their ratios to the first.','compare.plot-tab')
        tab.rrfChanged=lambda: self.refreshCompare(force=True)
        self.ui.PlotWidget.currentChanged.connect(self.compareTabShown)
        tab.show_entries([],'Open a SPEC file: the reflectivities saved in its workbook are compared here.')

    def showErrorContributions(self):
        """Help > Error contributions (#213): the window, kept once made, refreshed each time it is opened."""
        from errorwindow import ErrorContributionsWindow
        w=getattr(self,'errorWindow',None)
        if w is None:
            w=ErrorContributionsWindow(self,loaded=self.loadedReflectivityForErrors,loaded_gid=self.loadedGidForErrors)
            self.errorWindow=w
        for page,got in ((w.reflectivity,self.loadedReflectivityForErrors),(w.gid,self.loadedGidForErrors)):
            if got() is not None:                     # the loaded file's own result when one is on show
                page.exampleComboBox.blockSignals(True)
                page.exampleComboBox.setCurrentIndex(1)
                page.exampleComboBox.blockSignals(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            w.reflectivity.refresh()
            if w.gidShown:
                w.gid.refresh()
        finally:
            QApplication.restoreOverrideCursor()
        w.show()
        w.raise_()

    def loadedGidForErrors(self):
        """(exp, result, label) of the GID map on show, rebuilt from its recipe with lss_core (the window's own map
        keeps no error parts); None when there is none or it cannot be rebuilt."""
        from lss_core import live
        if not getattr(self,'specFileName',None) or getattr(self,'pilGIDData',None) is None \
                or not getattr(self,'gidLevels',None):
            return None
        recipe=self.recipe(lambda name:self.gidScript(name,'Q'))
        if not recipe:
            return None
        key=(recipe,os.path.abspath(self.specFileName),os.path.getmtime(self.specFileName))
        if getattr(self,'_errorsGid',(None,None))[0]==key:
            return self._errorsGid[1]
        try:
            call=live.parse(recipe)
            exp=self.burnExperiment()
            _,res,used,_=live.remake(recipe,[int(s) for s in call.args[0]],exp)
        except Exception as e:                  # never a crash: the window says it is not available
            self.log.info('error contributions: the GID map could not be rebuilt (%s)',e)
            return None
        got=(exp,res,'%s, scans %s (the GID map on show)' % (os.path.basename(self.specFileName),listText(used)))
        self._errorsGid=(key,got)
        return got

    def initDynamicsTab(self):
        """F115 (#206): the Dynamics tab, just left of Compare: an interleaved run of GID and MCA steps on one
        time axis (lss_core.dynamics)."""
        from dynamicstab import DynamicsTab
        tab=DynamicsTab(self.ui.PlotWidget)
        self.keepSplitter(tab.splitter,[1052,1579],'Drag to share the width between the line cuts with the frame list '
                          '(left) and the panels over time (right); kept between sessions',least=120)
        self.keepSplitter(tab.cutsSplitter,[2579,859],'Drag to share the height between the line cuts (above) and '
                                                      'the frame list (below); kept between sessions',least=80)
        self.dynamicsTab=tab
        self.dynamicsResult=None
        k=self.ui.PlotWidget.indexOf(getattr(self,'compareTab',None)) if getattr(self,'compareTab',None) else -1
        if k>=0:
            self.ui.PlotWidget.insertTab(k,tab,'Dynamics')
        else:
            self.ui.PlotWidget.addTab(tab,'Dynamics')
        addendumtip.tab_tip(self.ui.PlotWidget,tab,'An interleaved run of GID and MCA steps on one time axis: the GID '
                            'line cuts, each peak\'s shape and the fluorescence line.','dynamics.plot-tab')
        tab.runRequested=self.dynamicsRun
        tab.exportRequested=self.dynamicsExport
        self.dynamicsSaveButton=self.addSaveButton(tab.exportPushButton,self.saveDynamicsToWorkbook,'dynamics',
                                                  'dynamics.save-workbook')

    def dynamicsLineOptions(self):
        """Fit lines' options for the Dynamics tab: the MCA tab's Fit options when they name a line (a centre,
        or an energy window under 3 keV wide), else None, and lss_core.dynamics fits the strongest line."""
        o=self.mcaFitOptions
        if o.centres or (o.x_range is not None and abs(o.x_range[1]-o.x_range[0])<3.0):
            return o
        return None

    def dynamicsRun(self):
        """Reduce the selected scans as one run (F115) and show it in the Dynamics tab."""
        from lss_core import dynamics as dynmod
        tab=self.dynamicsTab
        scans=sorted(int(n) for n in getattr(self,'selectedScanNums',[]) or [])
        if not getattr(self,'specFileName',None) or not scans:
            self.notify('Select the scans of a run in the scan list first (its GID and MCA steps together).',
                        title='Dynamics')
            return
        lopt=self.mcaLineOptions()
        fit=peaks.FitOptions(shape=tab.shape())
        line=self.dynamicsLineOptions()
        kw=dict(poisson=self.mcaFitPoisson(),detector_width=lopt['detector_width'],noise_kev=lopt['noise_kev'],
                strip_escapes=lopt['strip_escape'])
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res=dynmod.run(self.burnExperiment(),scans,fit=fit,mca_options=line,channels=self.mcaChannels() or None,
                           errors=self.errorModel,dose='photons',line_kw=kw)
        except (ValueError,KeyError,IndexError,OSError) as e:
            self.notify('Dynamics: %s' % e,title='Dynamics')
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.dynamicsResult=res
        # the recipe of this run, with the error model it ran with (#600), as the Experiment layout's Dynamics page
        self.dynamicsRecipe=dynmod.recipe(scans,fit=fit,mca_options=line,dose='photons',errors=self.errorModel)
        tab.show_result(res)
        self.ui.PlotWidget.setCurrentWidget(tab)
        self.notify('Dynamics: %s' % tab.infoLabel.text(),title='Dynamics',level='info')
        self.scriptLine('from lss_core import dynamics\nfrom lss_core.fitcore import peaks\nrun = dynamics.run(exp, %r, fit=peaks.FitOptions(shape=%r), '
                        'mca_options=%s, dose=%r)' % (scans,tab.shape(),
                                                      'peaks.%r' % (res.line_options,) if res.line_options is not None
                                                      else None,'photons'))

    def dynamicsExport(self):
        res=getattr(self,'dynamicsResult',None)
        if res is None:
            self.messageBox('Reduce a run first (Use selected scans).')
            return
        name=QFileDialog.getSaveFileName(caption='Export the run (the name gets _dynamics.txt)',
                                         directory=self.directory)[0]
        if name=='':
            return
        stem=self.exportStem(name,('_dynamics.txt',))
        existed=[p for p in (stem+'_dynamics.txt',) if os.path.exists(p)]
        try:
            path=res.save(stem)
        except OSError as e:
            self.notify('Dynamics: not written (%s)' % e,title='Export')
            return
        self.exportNotice([path],existed)
        self.scriptLine('run.save(%r)' % stem)

    def saveDynamicsToWorkbook(self):
        """The run in the workbook (F115), which keeps at most 8 columns per result: per peak, its area and
        height, and its centre and FWHM (d and the coherence length follow from them); and the line's areas.
        Each with the time, the dose, the scan and the point."""
        res=getattr(self,'dynamicsResult',None)
        if res is None:
            self.saveNotice('Reduce a run first (Use selected scans).')
            return
        from lss_core import dynamics as dynmod
        items=dynmod.workbook_items(res,self.dynamicsTab.shape())
        rec=getattr(self,'dynamicsRecipe',None)      # the run's recipe, errors= named (#600), so live.remake can remake it
        if rec:
            items=[dict(it,recipe=rec) for it in items]
        self.saveToWorkbook('other',items,auto=False)

    def compareTabShown(self,*args):
        if self.ui.PlotWidget.currentWidget() is getattr(self,'compareTab',None):
            self.refreshCompare()

    def compareChanged(self):
        """The workbook changed: refresh the Compare tab if it is on show (else when shown)."""
        if self.ui.PlotWidget.currentWidget() is getattr(self,'compareTab',None):
            self.refreshCompare(force=True)

    def refreshCompare(self,force=False):
        from lss_core import compare
        tab=getattr(self,'compareTab',None)
        if tab is None:
            return
        if not getattr(self,'specFileName',None):
            self.compareKey=None
            tab.show_entries([],'Open a SPEC file: the reflectivities saved in its workbook are compared here.')
            return
        path=self.workbookPath()
        if not os.path.exists(path):
            self.compareKey=None
            tab.show_entries([],'No workbook yet: reductions are saved in it as they are made.')
            return
        key=(path,os.path.getmtime(path),tab.label())
        if key==self.compareKey and not force:
            return
        try:
            positions={n:p.get('Sample_X') for n,p in self.specPar.items() if isinstance(p,dict)}
            items=compare.entries(self.openWorkbook(),label=tab.label(),positions=positions)
        except Exception as e:
            self.log.info('Compare tab not read: %s',e,exc_info=True)
            tab.show_entries([],'The workbook could not be read: %s (detail in the log).' % e)
            self.compareKey=None
            return
        tab.show_entries(items,'%d saved %s curve%s in %s' % (len(items),tab.label(),'s' if len(items)!=1 else '',
                                                               os.path.basename(path)))
        self.compareKey=key

    # ---- F83 phase 1c (owner, 2026-11-24: a tab in the main window): the sample timeline ----

    def initTimelineTab(self):
        """The Timeline tab, last: a view of lss_core.timeline, built when the
        tab is shown and rebuilt when the SPEC file changed (a new file, or
        scans added by Update or Live)."""
        from timelineview import TimelineTab
        tab=TimelineTab(self.ui.PlotWidget)
        self.timelineTab=tab
        self.timelineKey=None
        self.ui.PlotWidget.addTab(tab,'Timeline')
        addendumtip.tab_tip(self.ui.PlotWidget,tab,'The sample timeline: scans, new-sample marks, re-referencing, '
                            'aborts, sx moves and sample-height scans on one time axis.','timeline.plot-tab')
        tab.view.scanClicked.connect(self.timelineScanClicked)
        tab.view.resultClicked.connect(self.timelineResultClicked)
        tab.view.answerGiven.connect(self.timelineAnswer)
        tab.view.noteWanted.connect(self.timelineAddNote)
        tab.view.rangeSelected.connect(self.timelineRangeSelected)
        tab.doseCheckBox.setChecked(bool(self.prefs.get('timeline_dose',False)))
        tab.doseCheckBox.toggled.connect(self.timelineDoseToggled)
        tab.envComboBox.currentIndexChanged.connect(self.timelineEnvChanged)
        self.ui.PlotWidget.currentChanged.connect(self.timelineTabShown)
        tab.show_message('Open a SPEC file: its timeline is drawn here.')

    def timelineOnShow(self):
        """True while the Timeline tab is on show, or a follower of it (the Experiment layout's Session page)."""
        tab=getattr(self,'timelineTab',None)
        if tab is None:
            return False
        return self.ui.PlotWidget.currentWidget() is tab or any(f.isVisible() for f in tab.followers)

    def timelineFollower(self,parent=None):
        """The owner, 2026-12-23 ("Embed the Timeline"): this window's timeline on another page (the Experiment
        layout's Session page), live. A TimelineTab that draws what the Timeline tab draws (TimelineTab.add_follower)
        and has the timeline read when it is shown; None without a Timeline tab."""
        from timelineview import TimelineTab
        lead=getattr(self,'timelineTab',None)
        if lead is None:
            return None
        tab=TimelineTab(parent)
        tab.setObjectName('expSessionTimeline')
        lead.add_follower(tab)
        tab.shown.connect(lambda: QTimer.singleShot(0,self.updateTimeline))
        return tab

    def timelineTabShown(self,*args):
        if self.ui.PlotWidget.currentWidget() is getattr(self,'timelineTab',None):
            self.updateTimeline()

    TIMELINE_TASK='Timeline'                   # #477: the label of its readings on a worker (status bar, Cancel)

    def updateTimeline(self,force=False):
        """Read the timeline of the open SPEC file again if it changed. #477: the reading runs on a worker
        (timelineWork, by runInBackground: the window keeps handling events, the status bar shows it with Cancel),
        then the view draws only what changed. Asked again while a reading runs: once more after it."""
        tab=getattr(self,'timelineTab',None)
        spec=getattr(self,'specFileName',None)
        if tab is None:
            return
        if not spec or not os.path.exists(spec):
            self.timelineKey=None
            tab.show_message('Open a SPEC file: its timeline is drawn here.')
            return
        book=self.workbookPath()
        key=(spec,os.path.getmtime(spec),os.path.getsize(spec),os.path.getmtime(book) if os.path.exists(book) else None)
        if key==self.timelineKey and not force:
            return
        if self.TIMELINE_TASK in self.backgroundLabels:      # one is being read: this one follows it
            self.timelineAgain=bool(force or getattr(self,'timelineAgain',False))
            return
        held=getattr(self,'_specExperiment',None)
        rows,data=self.timelineResults()
        notes=self.timelineNotes()
        out=None
        try:
            try:
                out=self.runInBackground(self.TIMELINE_TASK,timelineWork,spec,held,self.timelineFitCache(spec),
                                         self.prefs.get('timeline_env'),rows,data,
                                         build_cache=self.timelineBuildCache(spec))
            except progressmod.Cancelled:
                self.timelineAgain,self.timelineDoseAgain=None,False   # Cancel drops what was asked meanwhile
                if getattr(self,'timelineDrawn',None)!=spec:     # a file just opened: the old one's timeline is not it
                    tab.show_message('The reading of %s was cancelled: show the tab again to read it.'
                                     % os.path.basename(spec))
                    self.timelineKey=self.timelineDrawn=self.timelineExperiment=None
            except Exception as e:
                self.log.info('timeline of %s not drawn: %s',spec,e,exc_info=True)
                if getattr(self,'specFileName',None)==spec:      # not the error of another file's reading
                    tab.show_message('The timeline could not be read: %s (detail in the log).' % e)
                    self.timelineKey=None
            if isinstance(out,dict) and getattr(self,'specFileName',None)==spec:   # not another file opened meanwhile
                if getattr(self,'_specExperiment',None) is held:
                    self._specExperiment=out['held']             # #414: one Experiment for the window
                if getattr(self,'timelineDrawn',None)!=spec:
                    tab.view.dose=None                           # another file's: not drawn on this one
                tab.view.reduced=out['reduced']
                tab.view.env=self.timelineEnvChoices(out['held'][1],out['columns'],out['pick'],out['env'])
                tab.show_timeline(out['tl'],os.path.basename(spec),notes)
                self.timelineKey,self.timelineDrawn=key,spec
                if tab.doseCheckBox.isChecked():
                    self.updateTimelineDose()
        finally:
            self.timelineFollowUp()                          # also when the drawing raised

    def timelineFollowUp(self):
        """The timeline asked for while a reading ran (``timelineAgain``: the ``force`` of the request) is read once
        more now that it is over (#477); a forced reading takes the saved Environment column, so it also redoes
        a column chosen meanwhile. Called after every reading and every column read."""
        again=getattr(self,'timelineAgain',None)
        self.timelineAgain=None
        if again is not None:                                # the reading draws the dose too: not worked out twice
            def reread():
                self.updateTimeline(force=again)
                if getattr(self,'timelineDoseAgain',False) and self.TIMELINE_TASK not in self.backgroundLabels:
                    self.timelineDoseAgain=False             # the reading did not draw it (unchanged, cancelled)
                    self.updateTimelineDose()
            QTimer.singleShot(0,reread)
        elif getattr(self,'timelineDoseAgain',False):        # Dose asked for while busy (the reading may not draw it)
            self.timelineDoseAgain=False
            QTimer.singleShot(0,self.updateTimelineDose)

    def timelineScaleCache(self,spec):
        """#477: the burn tests' dose scales of SPEC file ``spec`` (timelineDoseWork), kept between ticks; one dict
        per file, as timelineFitCache."""
        spec=os.path.abspath(spec)
        held=getattr(self,'_timelineScaleCache',None)
        if held is None or held[0]!=spec:
            held=self._timelineScaleCache=(spec,{})
        return held[1]

    def timelineFolderCache(self,spec):
        """#477/#496: the image folders' listings of SPEC file ``spec`` (an lss_core.experiment.FrameListing), one
        per file."""
        from lss_core.experiment import FrameListing
        spec=os.path.abspath(spec)
        held=getattr(self,'_timelineFolderCache',None)
        if held is None or held[0]!=spec:
            held=self._timelineFolderCache=(spec,FrameListing())
        return held[1]

    def timelineBuildCache(self,spec):
        """#502: what a timeline build of SPEC file ``spec`` lends the next one (lss_core.timeline.build's ``cache``),
        so that a live tick makes again only the scans and comments that changed. One dict per file, as
        timelineFitCache."""
        spec=os.path.abspath(spec)
        held=getattr(self,'_timelineBuildCache',None)
        if held is None or held[0]!=spec:
            held=self._timelineBuildCache=(spec,{})
        return held[1]

    def timelineFitCache(self,spec):
        """#476/#477: the sample-height fits of SPEC file ``spec``, kept between timeline builds (lss_core.timeline.build's
        ``fit_cache``), so that a live tick fits only the height scans that are new or changed. One dict per file:
        opening another file starts a new one (and lets the last one go)."""
        spec=os.path.abspath(spec)
        held=getattr(self,'_timelineFitCache',None)
        if held is None or held[0]!=spec:
            held=self._timelineFitCache=(spec,{})
        return held[1]

    # ---- F107 (owner, 2026-11-24, Q-TL-7): the sx line coloured by the dose received ----

    def timelineDoseToggled(self,on):
        self.setPreference('timeline_dose',bool(on))
        self.updateTimelineDose()

    def updateTimelineDose(self):
        """Work out the dose each spot has received (lss_core.timeline.dose_track)
        and colour the sx line by it; kept while the file is unchanged. #477: worked out on a worker
        (timelineDoseWork), the burn tests' scales kept for the file (timelineScaleCache)."""
        tab=getattr(self,'timelineTab',None)
        if tab is None or tab.view.timeline is None:
            return
        if not tab.doseCheckBox.isChecked():
            tab.view.set_dose(None)
            return
        cached=getattr(self,'timelineDoseCache',(None,None))
        if cached[0]==self.timelineKey and cached[1] is not None:
            tab.view.set_dose(cached[1])
            return
        if self.TIMELINE_TASK in self.backgroundLabels:      # a reading runs: asked again once it is over
            self.timelineDoseAgain=True
            return
        spec=self.specFileName
        held=getattr(self,'_specExperiment',None)
        key=self.timelineKey
        out=None
        try:
            try:
                self.ui.statusBar.showMessage('Timeline: working out the dose of every scan and the burn tests...',5000)
                out=self.runInBackground(self.TIMELINE_TASK,timelineDoseWork,spec,held,tab.view.timeline,
                                         (self.prefs.get('burn') or {}).get('beam_width'),self.timelineNotes(),
                                         self.timelineScaleCache(spec),self.timelineFolderCache(spec))
            except progressmod.Cancelled:
                self.timelineAgain,self.timelineDoseAgain=None,False   # Cancel drops what was asked meanwhile
                return                                       # as it was; Dose stays ticked, asked again next time
            except Exception as e:
                self.log.info('timeline dose not worked out: %s',e,exc_info=True)
                self.notify('The dose could not be worked out for the timeline: %s' % e,title='Timeline')
                tab.view.set_dose(None)
                return
        finally:
            self.timelineFollowUp()                          # a reading asked for while the dose ran
        if self.specFileName!=spec or self.timelineKey!=key:
            return                                           # another file or reading meanwhile: not this one's
        held2,track,width,height,source=out
        if getattr(self,'_specExperiment',None) is held:
            self._specExperiment=held2
        if not tab.doseCheckBox.isChecked():                 # unticked meanwhile
            return
        self.timelineDoseCache=(self.timelineKey,track)
        tab.view.set_dose(track)
        scales=[s for s in track.scales.values() if s is not None]
        addendumtip.tip(tab.doseCheckBox,tab.doseCheckBox.toolTip().split('\n\n')[0]+'\n\n'+'\n'.join(
            ['%d scans, %s; beam %g x %.3g mm (%s).' % (len(track.rows),track.unit or 'no dose',width,height,
                                                      source or 'default')]
            +['Scale: %s' % s.describe(track.unit) for s in scales]+track.notes),'timeline.dose')

    def timelineNotes(self):
        """The timeline's notes and answers, from the workbook's Saved rows of
        kind 'note' (research §5); none when there is no workbook yet (it is
        not created to look)."""
        from lss_core import timeline as timelinemod
        sig=self.timelineBookSignature()
        if sig is None:
            return []
        held=self.timelineBookCache()
        if held.get('sig')==sig and 'notes' in held:
            return held['notes']
        try:
            notes=timelinemod.notes_from_rows(self.openWorkbook().results(timelinemod.NOTE_KIND))
            if held.get('sig')!=sig:
                held.clear()
            held['sig']=sig
            held['notes']=notes
            return notes
        except Exception as e:
            self.log.info('timeline notes not read: %s',e,exc_info=True)
            return []

    def timelineSaveNote(self,item):
        from lss_core import timeline as timelinemod
        try:
            wb=self.openWorkbook()
            rid=wb.add_result(timelinemod.NOTE_KIND,origin='user',**item)
            self.saveWorkbook(wb)
        except Exception as e:
            self.workbookCache=None
            self.notify('The note could not be saved in the workbook %s: %s' % (self.workbookPath(),e),title='Timeline')
            return None
        self.updateTimeline(force=True)
        return rid

    def timelineAnswer(self,t,after_scan,answer):
        """The user's answer to a "set sh 0: new sample?" (F83): a note in the
        workbook; the latest answer is the one drawn."""
        from lss_core import timeline as timelinemod
        clock=self.timelineTab.view.clock(t,True)
        item=timelinemod.note_item(t,answer,'set sh 0 at %s (after scan %d): %s' % (clock,after_scan,answer),
                                   scans=[after_scan] if after_scan else [],event='set-zero',answer=answer)
        if self.timelineSaveNote(item):
            self.notify('Timeline: the set sh 0 at %s marked "%s" (a note in the workbook).' % (clock,answer),
                        title='Timeline',level='info')

    def timelineAddNote(self,t):
        """A note at time t on the timeline: its first line is its title."""
        from PyQt5.QtWidgets import QInputDialog
        from lss_core import timeline as timelinemod
        clock=self.timelineTab.view.clock(t,True)
        text,ok=QInputDialog.getMultiLineText(self,'Timeline note','A note at %s (the first line is its title):' % clock,'')
        text=str(text or '').strip()
        if not ok or not text:
            return
        before=[s.scan for s in getattr(self.timelineTab.view.timeline,'spans',[]) if s.t0<=t]
        item=timelinemod.note_item(t,text.split('\n',1)[0][:60],text,scans=before[-1:])
        self.timelineSaveNote(item)

    def timelineEnvChoices(self,exp,cols,pick,track):
        """Fill the Environment choice with the file's columns ``cols`` (environment_columns: environment-like names
        first), choose ``pick`` and return its ``track`` (timelineWork chose and read them: the remembered column if
        the file has it, else the first environment-like one, else none). #477: the list is made again only when
        its columns are others (a live tick changes only how many scans have them, in the tooltips), so that a tick
        does not close the list while it is open."""
        box=self.timelineTab.envComboBox
        names=[(c,env) for c,_k,env in cols]
        box.blockSignals(True)
        if names!=getattr(self,'timelineEnvNames',None) or box.count()!=len(cols)+1:
            box.clear()
            box.addItem('Environment: none','')
            for c,_k,env in cols:
                box.addItem('Environment: %s%s' % (c,' (environment?)' if env else ''),c)
            self.timelineEnvNames=names
        for i,(c,k,env) in enumerate(cols,1):
            box.setItemData(i,'%s: in %d scan%s%s' % (c,k,'s' if k!=1 else '',
                            '; its name looks like an environment reading' if env else ''),Qt.ToolTipRole)
        box.setCurrentIndex(max(0,box.findData(pick)))
        box.blockSignals(False)
        self.timelineExperiment=exp
        return track

    def timelineEnvChanged(self,*args):
        from lss_core import timeline as timelinemod
        tab=getattr(self,'timelineTab',None)
        exp=getattr(self,'timelineExperiment',None)
        if tab is None or exp is None:
            return
        name=str(tab.envComboBox.currentData() or '')
        before=self.prefs.get('timeline_env')                # None: nothing saved (the first such column is taken)
        self.setPreference('timeline_env',name)
        if not name:
            tab.view.set_env(None)
        if self.TIMELINE_TASK in self.backgroundLabels:      # a reading runs: one more after it, with this column
            self.timelineAgain=True
            return
        if not name:
            return
        def read(progress):                                  # Cancel stops it after its one step
            p=progressmod.ensure(progress)
            p.start(1,'the environment column')
            track=timelinemod.column_track(exp,name)
            p.step()
            return track
        try:
            track=self.runInBackground(self.TIMELINE_TASK,read)
        except progressmod.Cancelled:
            self.timelineAgain,self.timelineDoseAgain=None,False   # Cancel drops what was asked meanwhile
            shown=str(getattr(tab.view.env,'name','') or '')   # Cancel: the combo goes back to the track the lane
            tab.envComboBox.blockSignals(True)                 # still shows, the preference to what it was
            tab.envComboBox.setCurrentIndex(max(0,tab.envComboBox.findData(shown)))
            tab.envComboBox.blockSignals(False)
            if before is None:                                 # as it was: not saved, so not a chosen "none"
                self.prefs.pop('timeline_env',None)
                prefs_store.save(self.prefs)
            else:
                self.setPreference('timeline_env',before)
            track=statusprogress.BUSY
        finally:
            self.timelineFollowUp()                          # a request made during the column read
        if track is not statusprogress.BUSY and str(tab.envComboBox.currentData() or '')==name:
            tab.view.set_env(track)                          # #477: the environment lane alone drawn again

    def timelineResults(self):
        """The workbook's saved results and their data, read in one pass, for the reduced lane (phase 1d; #477: read
        here, placed on the timeline by timelineWork); none when there is no workbook yet (it is not created to
        look)."""
        sig=self.timelineBookSignature()
        held=self.timelineBookCache()
        if sig is not None and held.get('sig')==sig and 'results' in held:
            return held['results']
        rows,data=[],{}
        if sig is not None:
            try:
                wb=self.openWorkbook()
                rows,data=wb.results(),wb.all_data()
            except Exception as e:
                self.log.info('timeline: the workbook was not read: %s',e,exc_info=True)
                return rows,data
            if held.get('sig')!=sig:
                held.clear()
            held['sig']=sig
            held['results']=(rows,data)
        return rows,data

    def timelineBookSignature(self):
        """(path, modification time, size) of the workbook, None when there is none (#477: what the timeline's saved
        results and notes are kept by, not read in the window's thread at every tick)."""
        path=self.workbookPath()
        try:
            st=os.stat(path)
        except OSError:
            return None
        return (os.path.abspath(path),st.st_mtime_ns,st.st_size)

    def timelineBookCache(self):
        held=getattr(self,'_timelineBookCache',None)
        if held is None:
            held=self._timelineBookCache={}
        return held

    def timelineResultClicked(self,rid):
        """A saved result clicked on the reduced lane: a reflectivity is ticked on
        the Compare tab; another kind's scans are selected."""
        item=next((it for it in getattr(self.timelineTab.view,'reduced',[]) if it.rid==rid),None)
        if item is None:
            return
        if item.kind=='reflectivity' and getattr(self,'compareTab',None) is not None:
            self.ui.PlotWidget.setCurrentWidget(self.compareTab)
            self.refreshCompare(force=True)
            self.compareTab.tick(rid)
            return
        self.timelineScanClicked(item.scans[0])
        lw=self.ui.scanListWidget
        want={int(n) for n in item.scans}
        lw.blockSignals(True)
        for r in range(lw.count()):
            lw.item(r).setSelected(itemScan(lw.item(r)) in want)
        lw.blockSignals(False)
        lw.itemSelectionChanged.emit()

    def timelineRangeSelected(self,t0,t1):
        """#322 (d): a range dragged along the timeline's time axis: the scans running in it are selected in the
        scan list, as one action (the selection handler runs once)."""
        v=self.timelineTab.view
        scans=set(v.scans_between(t0,t1))
        lw=self.ui.scanListWidget
        rows=[r for r in range(lw.count()) if itemScan(lw.item(r)) in scans]
        if not rows:
            self.notify('Timeline: no scan in the list runs between %s and %s.' % (v.clock(t0,True),v.clock(t1,True)),
                        title='Timeline',level='info')
            return
        lw.blockSignals(True)
        lw.clearSelection()
        for r in rows:
            lw.item(r).setSelected(True)
        lw.blockSignals(False)
        lw.scrollToItem(lw.item(rows[0]))
        lw.itemSelectionChanged.emit()

    def timelineScanClicked(self,scan):
        """A scan bar or an sh scan clicked on the timeline: select that scan."""
        lw=self.ui.scanListWidget
        rows=[r for r in range(lw.count()) if itemScan(lw.item(r))==int(scan)]
        if not rows:
            self.notify('Scan %d is not in the scan list (Update the SPEC file).' % scan,title='Timeline',level='info')
            return
        lw.blockSignals(True)
        lw.clearSelection()
        lw.item(rows[0]).setSelected(True)
        lw.setCurrentRow(rows[0])
        lw.blockSignals(False)
        lw.scrollToItem(lw.item(rows[0]))
        lw.itemSelectionChanged.emit()

    # ---- F112 (owner, 2026-11-26): the plot options of each tab ----

    def initPlotOptions(self):
        """'Plot options...' at the right of the tab bar: the options of the
        plots of the tab on show (plotoptions.PlotOptionsDialog), kept per tab
        between sessions (preference plot_options) and applied by the
        canvases at every draw (mplwidget.apply_plot_options)."""
        from PyQt5.QtWidgets import QToolButton
        b=QToolButton(self)
        b.setObjectName('plotOptionsToolButton')
        b.setText('Plot options...')
        b.clicked.connect(self.showPlotOptions)
        self.ui.PlotWidget.setCornerWidget(b,Qt.TopRightCorner)
        b.show()
        self.plotOptionsButton=b
        self.plotOptionsDialog=None
        self.registerPlotCanvases()
        self.ui.PlotWidget.currentChanged.connect(self.plotOptionsTabChanged)
        self.plotOptionsTabChanged()

    def plotTabKey(self,i=None):
        pw=self.ui.PlotWidget
        i=pw.currentIndex() if i is None else i
        page=pw.widget(i)
        return page.objectName() if page is not None and page.objectName() else pw.tabText(i)

    def plotTabCanvases(self,i):
        """The canvases the options of tab ``i`` apply to (not the ROI close-up, a compact panel)."""
        from mplwidget import MplCanvas
        page=self.ui.PlotWidget.widget(i)
        if page is None:
            return []
        return [c for c in page.findChildren(MplCanvas) if c.objectName()!='pilRoiCanvas']

    def plotTabPanels(self,i):
        """The pyqtgraph panels of tab ``i`` that take its plot options (#475: the MCA spectra)."""
        from views.spectra import SpectraPanel
        page=self.ui.PlotWidget.widget(i)
        return page.findChildren(SpectraPanel) if page is not None else []

    def registerPlotCanvases(self):
        """The tabs' canvases take their tab's options; matplotlib's own
        "Customize" icon leaves their toolbars (owner, 2026-11-26: one entry,
        Plot options; its editor is "Axes and curves..." inside it). Other
        windows' toolbars (Ref Patch, the burn test) keep it."""
        for i in range(self.ui.PlotWidget.count()):
            key=self.plotTabKey(i)
            for p in self.plotTabPanels(i):
                p.plot_options=(lambda k=key: self.plotOptions(k))
            for c in self.plotTabCanvases(i):
                c.plot_options=(lambda k=key: self.plotOptions(k))
                tb=getattr(c,'toolbar',None)
                act=getattr(tb,'_actions',{}).get('edit_parameters') if tb is not None else None
                if act is not None:
                    act.setVisible(False)

    def plotTabAxes(self,key):
        """The plots of tab ``key`` as (plot id, name, axes): every drawn axes
        of its canvases but colour bars and the residual strips (the plot id
        keys a plot's entry in the options, F114)."""
        import mplwidget
        out=[]
        for i in range(self.ui.PlotWidget.count()):
            if self.plotTabKey(i)!=key:
                continue
            for p in self.plotTabPanels(i):          # #475: a pyqtgraph panel answers for itself (plotoptions.py)
                t=p.drawn_texts()
                what=' '.join(str(t['y'] or t['title'] or 'untitled').split())[:50]
                out.append((p.plot_id(),'Plot %d: %s' % (len(out)+1,what),p))
            for c in self.plotTabCanvases(i):
                for k,ax in enumerate(mplwidget.main_axes(c.figure),getattr(c,'plot_first',0)):
                    what=mplwidget.drawn_text(ax.yaxis.label) or mplwidget.drawn_text(ax.title) or 'untitled'
                    what=' '.join(str(what).split())[:50]
                    out.append((mplwidget.plot_id(c.plot_name(),k),'Plot %d: %s' % (len(out)+1,what),ax))
        return out

    def plotOptions(self,key):
        return (self.prefs.get('plot_options') or {}).get(key)

    def setPlotOptions(self,key,opts):
        """Keep tab ``key``'s options (all 'as drawn': none kept) and redraw its plots."""
        import copy
        import mplwidget
        moved=self.plotRangesChanged(self.plotOptions(key),opts)
        allopts=copy.deepcopy(self.prefs.get('plot_options') or {})
        if mplwidget.plot_options_set(opts):
            allopts[key]=copy.deepcopy(dict(opts))   # never the window's own objects: an edit in place would not be saved
        else:
            allopts.pop(key,None)
        self.setPreference('plot_options',allopts)
        self.plotOptionsTabChanged()
        for i in range(self.ui.PlotWidget.count()):
            if self.plotTabKey(i)==key:
                views=self.plotTabViews(i)               # the zoom the user is looking at (owner, 2026-12-01)
                for c in self.plotTabCanvases(i):        # what ax.clear() would keep of the earlier choice
                    mplwidget.reset_plot_options(c.figure)
                self.redrawPlotTab(i)
                self.restorePlotTabViews(i,views,moved)

    @staticmethod
    def plotRangesChanged(old,new):
        """The plot ids whose fixed ranges (This plot) differ between the options ``old`` and ``new``."""
        a,b=(old or {}).get('plots') or {},(new or {}).get('plots') or {}
        return {p for p in set(a)|set(b)
                if any(((a.get(p) or {}).get(k) or None)!=((b.get(p) or {}).get(k) or None) for k in ('xlim','ylim'))}

    def plotTabViews(self,i):
        """The view of every plot of tab ``i`` now: per canvas, [(plot id, x scale, y scale, x limits, y limits)]."""
        import mplwidget
        out=[(p,[(p.plot_id(),)+p.scales()+p.view_range()]) for p in self.plotTabPanels(i)]
        for c in self.plotTabCanvases(i):
            out.append((c,[(mplwidget.plot_id(c.plot_name(),k),ax.get_xscale(),ax.get_yscale(),ax.get_xlim(),
                            ax.get_ylim()) for k,ax in enumerate(mplwidget.main_axes(c.figure),
                                                                 getattr(c,'plot_first',0))]))
        return out

    def restorePlotTabViews(self,i,views,skip=()):
        """Put back the views ``plotTabViews`` took before a redraw for a change of plot options, which changes
        the style and not the data (the owner, 2026-12-01: "the plot loses its zoom due to redraw"). A plot keeps
        the redraw's view where its fixed ranges just changed (``skip``), its axes' scales changed, or the redraw
        made a different number of plots."""
        import mplwidget
        for c,before in views:
            if hasattr(c,'set_view_range'):          # #475: the spectra panel
                (pid,xs,ys,xl,yl),=before
                if pid not in skip and c.scales()==(xs,ys):
                    c.set_view_range((xl,yl))
                continue
            axes=mplwidget.main_axes(c.figure)
            if len(axes)!=len(before):
                continue
            for ax,(pid,xs,ys,xl,yl) in zip(axes,before):
                if pid in skip or (ax.get_xscale(),ax.get_yscale())!=(xs,ys):
                    continue
                ax.set_xlim(xl)
                ax.set_ylim(yl)
            c.draw_idle()

    def copyPlotOptionsToAllTabs(self,opts):
        """F114: the tab-wide options of ``opts`` to every tab with plots;
        each keeps its own plots' entries (labels, ranges, curves)."""
        for i in range(self.ui.PlotWidget.count()):
            if not (self.plotTabCanvases(i) or self.plotTabPanels(i)):
                continue
            key=self.plotTabKey(i)
            mine=dict(self.plotOptions(key) or {})
            new=dict(opts)
            new['plots']=mine.get('plots') or {}
            self.setPlotOptions(key,new)

    def redrawPlotTab(self,i):
        """Redraw tab ``i``'s plots by the tab's own drawing, when it shows
        something (so that 'as drawn' undoes a choice), else the canvases as
        they are."""
        key=self.plotTabKey(i)
        redraws={
            'specPlotTab':(lambda: bool(getattr(self,'selectedScanNums',None)),self.updateSpecPlotData),
            # an array of frames: bool() of two or more raised, and the tab was not redrawn (#465 plan 2, fix round 1)
            'pilatusTab':(lambda: getattr(self,'selectedPilFramesNums',None) is not None
                                  and len(self.selectedPilFramesNums)>0,self.updatePilPlotData),
            'refTab':(lambda: len(getattr(self,'refData',[]) or [])>0,self.updateRefPlotData),
            'cutAreaTab':(lambda: len(getattr(self,'cutData',[]) or [])>0,self.updateCutPlotData),
            'mcaTab':(lambda: bool(getattr(self,'selectedMcaScanNums',None)),self.updateMcaPlotData),
            'tab_3':(lambda: bool(getattr(self,'selectedplotfiles_rows',None)),self.updatePlotPlot),
            'compareTab':(lambda: True,lambda: self.refreshCompare(force=True)),
        }
        done=False
        if key in redraws:
            when,how=redraws[key]
            try:
                if when():
                    how()
                    done=True
            except Exception:
                self.log.exception('plot options: the %s tab was not redrawn',key)
        if key=='mcaTab' and len(getattr(self,'mcaIntData',[]) or [])>0:
            try:
                self.updateMcaIntPlot(keep_fixed=True)
            except Exception:
                self.log.exception('plot options: the MCA integrals were not redrawn')
        for c in self.plotTabCanvases(i):
            c.draw_idle()
        return done

    def plotOptionsTabChanged(self,*_a):
        b=getattr(self,'plotOptionsButton',None)
        if b is None:
            return
        i=self.ui.PlotWidget.currentIndex()
        has=bool(self.plotTabCanvases(i) or self.plotTabPanels(i))
        b.setEnabled(has)
        name=self.ui.PlotWidget.tabText(i)
        set_=self.plotOptions(self.plotTabKey(i))
        b.setText('Plot options...' + (' *' if set_ else ''))
        if has:
            addendumtip.tip(b,'Font size, ticks and grid of the %s tab\'s plots%s.'
                            % (name,' (*: some are set for this tab)' if set_ else ''),'main.plot-options')
        else:
            b.setToolTip('The %s tab has no plots to set.' % name)
        d=getattr(self,'plotOptionsDialog',None)
        if d is not None and d.isVisible() and has and d.key!=self.plotTabKey(i):   # another tab: its options
            d.target(self.plotTabKey(i),name,mpl.rcParams['font.size'])

    def showPlotOptions(self):
        from plotoptions import PlotOptionsDialog
        self.registerPlotCanvases()             # canvases made since
        if self.plotOptionsDialog is None:
            self.plotOptionsDialog=PlotOptionsDialog(self,self.plotOptions,self.setPlotOptions,self.plotTabAxes,
                                                     self.copyPlotOptionsToAllTabs)
        i=self.ui.PlotWidget.currentIndex()
        self.plotOptionsDialog.target(self.plotTabKey(i),self.ui.PlotWidget.tabText(i),mpl.rcParams['font.size'])
        self.plotOptionsDialog.show()
        self.plotOptionsDialog.raise_()
        return self.plotOptionsDialog

    # ---- F74 (owner, 2026-11-22): residuals above the plots that show a fit ----

    def fitResidualsShown(self):
        return bool(self.prefs.get('fit_residuals',False))

    def drawFitResiduals(self,ax,items):
        """The residual panel above ``ax`` for ``items`` = (x, y, σ,
        lss_core.fitcore.peaks.FitResult or a list of them, colour): each fit's
        residuals inside its window, weighted by σ (lss_core.residuals). No
        panel when the switch is off or nothing is fitted."""
        rax=residuals.panel(ax,self.fitResidualsShown() and bool(items))
        if rax is None:
            moved=getattr(ax,'_lss_title','')
            if moved and not ax.get_title():          # the title had gone up to the panel
                ax.set_title(moved)
            ax._lss_title=''
            return None
        for x,y,s,fits,colour in items:
            x,y=np.asarray(x,float),np.asarray(y,float)
            s=None if s is None else np.asarray(s,float)*np.ones_like(y)
            for g in (fits if isinstance(fits,(list,tuple)) else [fits]):
                if not getattr(g,'peaks',None) or not np.all(np.isfinite(g.window)):
                    continue
                m=(x>=min(g.window))&(x<=max(g.window))
                if m.any():
                    residuals.draw(rax,x[m],y[m],g.model(x[m]),None if s is None else s[m],color=colour)
        title=ax.get_title() or getattr(ax,'_lss_title','')
        rax.set_title(title,fontsize=ax.title.get_fontsize())   # the title above the pair
        ax._lss_title=title
        ax.set_title('')
        return rax

    def drawCutResiduals(self,curves=None):
        curves=self.cutCurves() if curves is None else curves
        fits=dict(getattr(self,'cutFitResults',[]) or [])
        items=[(x,y,s,fits[label],'C%d' % (k%10) if label!='GID cut' else 'k')
               for k,(label,x,y,s,scale) in enumerate(curves) if label in fits]
        return self.drawFitResiduals(self.ui.cutPlotMplWidget.canvas.ax,items)

    def peakFitLabel(self):
        """The older Fit Peak dialog's curve label: 'fit', with χ²/dof while
        the residuals are shown (F74); None (no legend entry, as before) otherwise."""
        item=getattr(self,'peakFitResiduals',None)
        if not self.fitResidualsShown() or item is None:
            return None
        return residuals.chi2_label('fit',item[2])

    def drawPeakFitResiduals(self,ax,fitted):
        """F74 on the older Fit Peak dialog's plot on the Plot tab (the MCA tab's go to its spectra panel,
        mcaPlotSettings, #475): the
        residuals the fit minimised, (y − fit)/σ at the fitted points, in
        the panel above ``ax`` when the switch is on and ``fitted``; the
        panel removed otherwise."""
        item=getattr(self,'peakFitResiduals',None) if fitted else None
        rax=residuals.panel(ax,self.fitResidualsShown() and item is not None)
        if rax is None:
            return None
        x,r,_red=item
        residuals.draw(rax,x,r,np.zeros(len(r)),np.ones(len(r)),color='r')
        return rax

    def setFitResiduals(self,on):
        """View > Residuals above fits: kept between sessions; redraws the
        fits on show."""
        self.setPreference('fit_residuals',bool(on))
        if getattr(self,'specResidualItems',None):
            self.updateSpecPlotData()
        if getattr(self,'cutFitResults',None):
            self.drawCutResiduals()
            self.ui.cutPlotMplWidget.canvas.draw()
        if getattr(self,'burnResult',None) is not None and getattr(self,'uipdburn',None) is not None \
                and hasattr(self.uipdburn,'burnTrendPlotWidget'):
            self.plotBurnTrends(self.burnResult)
        self.refRedrawPreview()
        if getattr(self,'fitplotstatus',0)!=0:          # the older Fit Peak dialog's fits on show
            self.updatePlotPlot()
        if getattr(self,'mcafitplotstatus',0)==1:
            self.updateMcaPlotData()

    def fitCuts(self):
        """Fit every plotted cut (the "Fit peaks" button)."""
        curves=self.cutCurves()
        if not curves:
            self.messageBox('Make a line cut first: the fit works on the cuts in the plot.')
            return
        ax=self.ui.cutPlotMplWidget.canvas.ax
        for a in self.cutFitArtists:
            # only lines still on the plot: ax.clear() (Clear graph, a new cut) has detached the others,
            # and matplotlib refuses to remove a detached artist (the crash sweep, 2026-11-24)
            if getattr(a,'axes',None) is not ax:
                continue
            try:
                a.remove()
            except (ValueError,AttributeError,NotImplementedError):
                pass
        self.cutFitArtists=[]
        self.cutFitResults=[]
        self.cutFitDistance=[]
        opts=self.peakFitOptions
        self.cutFitOptionsUsed=opts            # the recipe of a saved fitted cut repeats this fit (#145)
        for k,(label,x,y,s,scale) in enumerate(curves):
            groups=peaks.fit_all(x,y,s,opts)
            self.cutFitResults.append((label,groups))
            dist=self.gidCutDistanceErrors(groups) if label=='GID cut' else None
            self.cutFitDistance.append(dist)
            colour=V.colour(k) if label!='GID cut' else 'k'
            for g in groups:
                if not g.peaks or not np.all(np.isfinite(g.window)):
                    continue
                xx=np.linspace(g.window[0],g.window[1],400)
                self.cutFitArtists.append(V.fit_line(ax,xx,scale*g.model(xx),colour_=colour,ls='--'))
                for p in g.peaks:
                    self.cutFitArtists.append(V.ref_line(ax,x=p.centre,colour_=colour,ls=':'))
            good=[g for g in groups if g.ok]
            text='; '.join(g.summary() for g in groups) if groups else 'no fit'
            if dist:
                text+=('; with the S4-detector distance\'s error (+/- %.2g mm): %s' % (
                    self.gidJoinInfo['distance']['error_mm'],', '.join(
                        'peak %d +/- %.2g' % (k+1,float(np.hypot(p.centre_err,d))) for g,row in zip(groups,dist)
                        for k,(p,d) in enumerate(zip(g.peaks,row)) if d is not None)))
            self.notify('Fit of %s: %s' % (label,text),title='Peak fit',level='info' if good else 'warning')
        self.drawCutResiduals(curves)
        self.ui.cutPlotMplWidget.canvas.draw()
        if self.cutFitDialog is not None:
            self.cutFitDialog.findChild(QLabel,'cutFitResultLabel').setText(self.cutFitSummary())
        if not any(l=='GID cut' for l,*_ in curves) and getattr(self,'specFileName',None):
            try:
                text=self.cutScript('fitted').rsplit('\n',1)[0]
                self.scriptLine('from lss_core.fitcore import peaks\n'+text+'\nfits = cut.fit(peaks.%r)' % (opts,))
            except Exception:
                pass

    def cutFitSummary(self):
        lines=[]
        for (label,groups),dist in zip(self.cutFitResults,self.cutFitDistances()):
            for g,row in zip(groups,dist):
                if not g.ok:
                    lines.append('%s: %s' % (label,g.message))
                for k,(p,d) in enumerate(zip(g.peaks,row)):
                    centre=('%.5g +/- %.2g' % (p.centre,p.centre_err) if d is None else
                            '%.5g +/- %.2g (fit %.2g, S4 distance %.2g)' % (p.centre,float(np.hypot(p.centre_err,d)),p.centre_err,d))
                    lines.append('%s #%d: centre %s, FWHM %.4g +/- %.2g, area %.4g +/- %.2g (chi2/dof %.2f)'
                                 % (label,k+1,centre,p.fwhm,p.fwhm_err,p.area,p.area_err,g.chi2_dof))
        return '\n'.join(lines) or 'not fitted yet'

    def cutFitDistances(self):
        """Per fitted cut, per group, per peak: the sigma its centre takes from the S4-detector distance's
        error (#498), or None; in the order of cutFitResults."""
        kept=getattr(self,'cutFitDistance',None) or []
        return [kept[i] if i<len(kept) and kept[i] is not None else [[None]*len(g.peaks) for g in groups]
                for i,(label,groups) in enumerate(self.cutFitResults)]

    def gidCutDistanceErrors(self,groups):
        """#498: the sigma each fitted centre of the GID cut takes from the S4-detector distance's error
        (lss_core.gid.centre_distance_error), per group and peak; None unless the cut is an in-plane (H) cut
        of a pinhole map made at a calibrated distance (a typed or the header's distance has no known error)."""
        kind=getattr(self,'gidCutKind',None)
        ji=getattr(self,'gidJoinInfo',None)
        if not kind or kind[0]!='H' or not getattr(self,'gidPinholeMap',False) or not ji:
            return None
        try:
            lam,alpha=float(self.wavelength[0]),float(self.truealpha[0])
        except (AttributeError,IndexError,TypeError,ValueError):
            return None
        beta=gidmod.cut_beta(kind[1:],alpha,lam)
        out=[[gidmod.centre_distance_error(ji,p.centre,'Q',alpha,lam,beta) for p in g.peaks] for g in groups]
        return out if any(d is not None for row in out for d in row) else None

    def saveCutFits(self):
        if not self.cutFitResults:
            self.messageBox('Fit the cuts first.')
            return
        name=QFileDialog.getSaveFileName(self,'Export the peak fits',os.path.join(self.directory,'peak_fits.txt'),
                                         'Text (*.txt *.csv)')[0]
        if not name:
            return
        with open(name,'w') as f:
            # #498: centre_err is the fit's; the S4-detector distance's part and the two in quadrature follow
            f.write('# cut\tpeak\tcentre\tcentre_err\tfwhm\tfwhm_err\theight\theight_err\tarea\tarea_err\tchi2_dof\tshape\tbackground'
                    '\tcentre_err_distance\tcentre_err_total\n')
            for (label,groups),dist in zip(self.cutFitResults,self.cutFitDistances()):
                for g,drow in zip(groups,dist):
                    for row,d in zip(g.table(),drow):
                        f.write('%s\t%d\t%s\t%.4f\t%s\t%s\t%s\t%s\n' % (label,row[0],'\t'.join('%.8g' % v for v in row[1:]),g.chi2_dof,
                                                                      g.options.shape,g.options.background,
                                                                      '' if d is None else '%.8g' % d,
                                                                      '%.8g' % (row[2] if d is None else float(np.hypot(row[2],d)))))
        self.notify('Peak fits saved: %s' % name,title='Peak fit',level='info')

    def showCutFitOptions(self):
        if self.cutFitDialog is None:
            self.cutFitDialog=self.buildCutFitDialog()
        else:
            self.cutFitDialog.refreshFields()       # the options as they are now (a restore may have changed them)
        self.dockWindow('cutfit',self.cutFitDialog)

    def buildCutFitDialog(self,which='cut'):
        """The options of "Fit peaks" (``which`` 'cut'): lss_core.fitcore.peaks.FitOptions, kept in the
        preferences. The MCA's ('mca') are the Fit setup sub-tab (#738), which this gives, already built."""
        if which=='mca':
            return getattr(self,'mcaFitSetup',None)
        from views import fitfields
        attr,pref='peakFitOptions','peak_fit'
        d=QDialog(self)
        d.setWindowTitle('Peak fit options')
        d.setObjectName('%sFitDialog' % which)
        lay=QVBoxLayout(d)
        form=QFormLayout()
        o=getattr(self,attr)
        f=fitfields.fields(d,o)
        shape,bg,npk,mpk,prom,win,fw,rng,cen,fix=(f[n] for n in fitfields.NAMES)
        for n in fitfields.NAMES[:-1]:
            form.addRow(fitfields.LABELS[n],f[n])
        form.addRow(fix)
        for n,(short,key) in fitfields.CUT_ENTRIES.items():
            addendumtip.tip(f[n],short,key)
        lay.addLayout(form)
        res=QLabel(self.cutFitSummary(),d)
        res.setObjectName('%sFitResultLabel' % which); res.setWordWrap(True)
        from PyQt5.QtCore import Qt as QtC
        res.setTextInteractionFlags(QtC.TextSelectableByMouse)
        addendumtip.tip(res,'The last fit of every cut; also in the Messages pane.','cuts.fit-result')
        lay.addWidget(res)
        buttons=QHBoxLayout()
        go=QPushButton('Fit now',d); go.setObjectName('cutFitNowPushButton'); go.setToolTip('Fit the plotted cuts with these options')
        save=QPushButton('Export results...',d); save.setObjectName('cutFitSavePushButton')
        addendumtip.tip(save,'Writes the last fits as a tab-separated table.','cuts.fit-export')
        close=QPushButton('Close',d)
        for w in (go,save,close):
            buttons.addWidget(w)
        lay.addLayout(buttons)

        shown={}            # what the energy fields show: a field left as shown keeps its value

        def refresh():
            """Show the options as they are."""
            shown.update(fitfields.show(f,getattr(self,attr)))

        def apply(*_):
            o=getattr(self,attr)
            xr,cs,wv,fv=fitfields.read(f,o,shown)
            new=peaks.FitOptions(shape=shape.currentText(),background=bg.currentText(),n_peaks=npk.value(),
                                 max_peaks=mpk.value(),min_prominence=prom.value(),window=wv,
                                 x_range=xr,centres=cs,fix_centres=fix.isChecked(),fwhm=fv)
            setattr(self,attr,new)
            self.setPreference(pref,peaks.options_to_dict(new))         # kept between sessions
            shown.update(fitfields.shown(f,shown.get('k',1.0)))
        for w in (shape,bg):
            w.currentIndexChanged.connect(apply)
        for w in (npk,mpk,prom,win,fw):
            w.valueChanged.connect(apply)
        for w in (rng,cen):
            w.editingFinished.connect(apply)
        fix.toggled.connect(apply)
        go.clicked.connect(lambda: (apply(),self.fitCuts()))
        save.clicked.connect(self.saveCutFits)
        close.clicked.connect(d.close)
        d.cutFitShapeComboBox,d.cutFitBackgroundComboBox,d.cutFitNumberSpinBox=shape,bg,npk
        d.cutFitRangeLineEdit,d.cutFitCentresLineEdit,d.cutFitNowPushButton=rng,cen,go
        d.refreshFields=refresh
        refresh()
        return d

    def addSaveButton(self,beside,handler,name,entry):
        """A Save button just after ``beside`` (an Export button) in its layout. ``entry``: the button's Addendum
        key, with the short tooltip every Save button shares."""
        b=QPushButton('Save',self)
        b.setObjectName('%sSaveWorkbookPushButton' % name)
        addendumtip.tip(b,'Save what is shown into this SPEC file\'s workbook as a new version.',entry)
        b.clicked.connect(handler)

        def find(layout):
            for k in range(layout.count()):
                it=layout.itemAt(k)
                if it.widget() is beside:
                    return layout,k
                if it.layout() is not None:
                    r=find(it.layout())
                    if r:
                        return r
            return None
        top=beside.parentWidget().layout() if beside.parentWidget() is not None else None
        found=find(top) if top is not None else None
        if found:
            found[0].insertWidget(found[1]+1,b)
        return b

    def workbookPath(self):
        return workbookmod.path_for(self.specFileName,self.directory)

    def saveToWorkbook(self,kind,items,auto=False,note=None):
        """Store ``items`` (dicts for lss_core.workbook.Workbook.add_result)
        in the workbook, with a note when asked for; returns the ids.
        ``auto``: saved because a reduction finished (owner, 2026-11-22): no
        note, no message when there is nothing, and a result identical to
        one already stored is not stored again."""
        if not getattr(self,'specFileName',None):
            if not auto:
                self.messageBox('Open a SPEC file first.')
            return []
        if not items:
            if not auto:
                self.messageBox('There is nothing to save here yet.')
            return []
        from PyQt5.QtWidgets import QInputDialog, QApplication
        from PyQt5.QtCore import Qt as QtC
        asked=note is None          # a caller that has asked already passes the note on (#570)
        if note is None:
            note=''
        self.lastSaveNote=note
        if not auto and asked:
            shift=bool(QApplication.keyboardModifiers() & QtC.ShiftModifier)
            if bool(self.prefs.get('save_asks_note',True)) != shift:   # owner 2026-11-21: ask every time, Shift skips
                note,ok=QInputDialog.getMultiLineText(self,'Note','A note for this saved version (optional):','')
                if not ok:
                    return []
                self.lastSaveNote=note
        try:
            with heartbeat.section('Save: workbook opened (read again if changed)'):
                wb=self.openWorkbook()
            if auto:
                with heartbeat.section('Save: already saved? (content looked up)'):
                    kept=[]
                    for it in items:
                        same=wb.find_content(workbookmod.content_key(kind,**it))
                        if same is None:
                            kept.append(it)
                        elif self.isShownItem(kind,it):
                            self.shownResults[kind]=same      # on screen: the result already stored
                    items=kept
                if not items:
                    return []
            with heartbeat.section('Save: workbook tables built (scans, settings, results)'):
                wb.set_scans(workbookmod.scan_rows(self.specData,self.specPar))
                wb.set_settings('peak_fit',peaks.options_to_dict(self.peakFitOptions))
                wb.set_settings('mca_fit',self.mcaFitOptionsDict())
                wb.set_settings('mca_preset',self.mcaPresetSettings())       # #636: the preset in full
                wb.set_settings('reduction',self.reductionSettings())
                wb.set_settings('reflectivity',self.reflectivityFieldSettings())   # #145
                run=self.refRunSettings()
                if run is not None:                     # #864, 2026-12-22: the run's median σ_Q, the file's own
                    wb.set_settings('qres_run',run)
                    self.refRunWritten=run
                if self.prefs.get('mca_elements',False) and self.mcaElementsMulti:     # #570: the file's own selection
                    sec=dict(wb.settings('mca_elements'))       # merged: a key this window does not set now is kept
                    sec.update({k:v for k,v in self.mcaElementsSettings().items() if not (k=='elements' and v is None)})
                    wb.set_settings('mca_elements',sec)
                # #828 (b): the counts series_for reads never unknown; waited for once for every item, and a wait
                # cancelled counts here only the files of the items' series (m04a d2: seriesScansOf, the job kept)
                need=[it for it in items if 'series' not in it]
                if need:
                    known=self.scanPointsKnown(self.seriesScansOf({int(n) for it in need for n in it.get('scans',[])}))
                for it in need:
                    it['series']=workbookmod.series_for(it.get('scans',[]),getattr(self,'seriesAll',[]),known)
                ids=[wb.add_result(kind,note=note,origin='auto' if auto else 'user',**it) for it in items]
            self.saveWorkbook(wb)
            for it,i in zip(items,ids):
                if self.isShownItem(kind,it):
                    self.shownResults[kind]=i
        except workbookmod.WorkbookReadOnly:
            self.workbookCache=None
            if auto:                            # quiet, as automatic saves are
                self.ui.statusBar.showMessage('Not saved: this reader is read-only (%s)' % self.readerLockText(),8000)
            elif getattr(self,'readerLockGivenUp',False):
                self.notify('Not saved: %s. File > Ask for the workbook\'s write access takes it back.'
                            % self.readerLockText(),title='Save')
            else:
                self.notify('Not saved: %s. This reader opened the workbook read-only (the yellow light); it tries '
                            'again every %d s.' % (self.readerLockText(),int(readerlock.REFRESH_S)),title='Save')
            return []
        except Exception as e:
            self.workbookCache=None             # what was added in memory but not written is dropped
            self.notify('Could not save to the workbook %s: %s' % (self.workbookPath(),e),title='Save')
            return []
        rows={r['id']:r for r in wb.results()}
        text='%s to %s: %s' % ('Saved automatically' if auto else 'Saved',os.path.basename(self.workbookPath()),
            '; '.join('%s %s, scans %s, %s v%d' % (i,rows[i]['kind'],rows[i]['scans'],rows[i]['label'] or '',
                                                   rows[i]['version']) for i in ids))
        if auto:                        # quiet: the status bar and the log, not the Messages pane
            self.ui.statusBar.showMessage(text,8000)
            self.log.info(text)
        else:
            self.notify(text,title='Save',level='info')
        with heartbeat.section('Save: Compare tab refreshed'):
            self.compareChanged()           # F105: the Compare tab follows what is saved
        return ids

    AUTO_SAVE_AFTER={'updateRefPlotData':'ref','updatePilCutData':'cut','updatePilGIDCutData':'cut','fitCuts':'cut',
                     'gidFinishMap':'gid','mcaSumAll':'mca','mcaFitLines':'mca','mcaIntMerge':'mca','burnTrends':'burn'}

    def wrapReductionsForAutoSave(self):
        """Each method that finishes a reduction (AUTO_SAVE_AFTER) is wrapped
        before the signals are connected, so that every way of reaching it
        schedules an automatic save; saves are made once the event loop is
        idle, one per kind however many of the methods ran."""
        import functools
        import inspect
        self.autoSavePending=[]
        self.shownResults={}          # workbook kind -> id of the saved result a display shows
        for name,which in self.AUTO_SAVE_AFTER.items():
            real=getattr(self,name)
            params=inspect.signature(real).parameters.values()
            nargs=None if any(p.kind==p.VAR_POSITIONAL for p in params) else \
                sum(1 for p in params if p.kind in (p.POSITIONAL_ONLY,p.POSITIONAL_OR_KEYWORD))

            @functools.wraps(real)
            def wrapped(*a,_real=real,_which=which,_n=nargs,**k):
                # a signal may pass arguments the method does not take (clicked's "checked")
                out=_real(*(a if _n is None else a[:_n]),**k)
                self.scheduleAutoSave(_which)
                return out
            setattr(self,name,wrapped)

    def scheduleAutoSave(self,which):
        if not bool(self.prefs.get('auto_save',True)) or getattr(self,'suppressAutoSave',False):
            return
        if which=='ref' and getattr(self,'refDoubtStale',False):
            return                  # #621: its recipe would remake other points (refDoubtQcCheck); Ref Patch again
        if which=='ref' and getattr(self,'refBoot',None) is not None:
            self.refBoot['save']=True                        # #374: saved once the bootstrap is done
            return
        if which=='ref' and getattr(self,'refSaveDeferred',False):
            timer=getattr(self,'refSaveTimer',None)
            if timer is None:
                timer=self.refSaveTimer=QTimer(self)
                timer.setSingleShot(True)
                timer.timeout.connect(lambda:self.scheduleAutoSave('ref'))
            timer.start(self.REF_TYPED_SAVE_DELAY_MS)       # restarted by each value typed
            return
        if which=='ref' and getattr(self,'refSaveTimer',None) is not None:
            self.refSaveTimer.stop()                         # a save now replaces the deferred one
        if which not in self.autoSavePending:
            self.autoSavePending.append(which)
            if len(self.autoSavePending)==1:
                QTimer.singleShot(0,self.flushAutoSave)

    def flushAutoSave(self):
        pending,self.autoSavePending=self.autoSavePending,[]
        for which in pending:
            self.autoSave(which)

    def openWorkbook(self):
        """The workbook of the open SPEC file, kept in memory between saves
        (opening one costs about 0.6 s per GID map in it); read again when
        the file changed outside the reader (Excel) or is another file."""
        path=self.workbookPath()
        ro=not self.workbookLock(path).writable          # D1: another reader writes it
        mtime=os.path.getmtime(path) if os.path.exists(path) else None
        cached=getattr(self,'workbookCache',None)
        if cached is not None and cached[0]==path and cached[1]==mtime and mtime is not None \
                and bool(getattr(cached[2],'read_only',False))==ro:
            return cached[2]
        wb=workbookmod.Workbook(path,read_only=ro)
        self.workbookCache=(path,mtime,wb)
        return wb

    # ---- D1 (owner): a second reader of the same SPEC file opens its workbook read-only ----

    def initReadOnlyLight(self):
        """The yellow light at the right of the status bar (D1: "a small
        yellow indicator light in the GUI shows that state"), hidden while
        this reader writes the workbook; the File menu's two actions on the
        write access (the owner's revised Q5: giving it up is one click);
        and the timer that keeps the lock alive, or tries again for it
        (lss_core.readerlock)."""
        from PyQt5.QtWidgets import QAction
        lab=QLabel(' read-only ',self.ui.statusBar)
        lab.setObjectName('readOnlyLightLabel')
        lab.setStyleSheet('QLabel{background:#f5c400;color:black;border-radius:3px;padding:0 4px;}')
        lab.setVisible(False)
        self.ui.statusBar.addPermanentWidget(lab)
        self.readOnlyLight=lab
        self.readerLock=None
        self.readerLockGivenUp=False      # this reader gave up the write access: not taken back by itself
        self.releaseRequestShown=None
        self.releaseRequestBox=None
        give=QAction("Give up the workbook's write access",self)
        give.setObjectName('actionGiveUpWriteAccess')
        addendumtip.tip(give,'Stops saving to this SPEC file\'s workbook, so that another reader can take it over.',
                        'main.give-up-write-access')
        give.triggered.connect(self.giveUpWriteAccess)
        ask=QAction("Ask for the workbook's write access",self)
        ask.setObjectName('actionAskWriteAccess')
        addendumtip.tip(ask,'Takes the workbook\'s write access when it is free, else asks the reader that holds it to give it up.',
                        'main.ask-write-access')
        ask.triggered.connect(self.askWriteAccess)
        self.ui.menuFile.insertAction(self.ui.actionQuit,give)
        self.ui.menuFile.insertAction(self.ui.actionQuit,ask)
        self.ui.menuFile.insertSeparator(self.ui.actionQuit)
        self.ui.actionGiveUpWriteAccess,self.ui.actionAskWriteAccess=give,ask
        lab.addAction(ask)                # right-click on the yellow light
        lab.setContextMenuPolicy(Qt.ActionsContextMenu)
        self.readerLockTimer=QTimer(self)
        self.readerLockTimer.setInterval(int(readerlock.REFRESH_S*1000))
        self.readerLockTimer.timeout.connect(self.readerLockTick)
        self.updateReadOnlyLight()

    def takeReaderLockAtOpen(self):
        """D1, the owner's revised Q5 (2026-11-25): the workbook's lock is
        taken when the SPEC file is opened (a .lock file beside it, a cost the
        owner accepts), so the yellow light means "another reader has this
        workbook" from the start. LSS_READER_LOCK_AT_OPEN=0 (the tests'
        setting, which open sample_data/ before moving the output folder)
        leaves it to the first time the workbook is needed."""
        if os.environ.get('LSS_READER_LOCK_AT_OPEN','1')=='0' or not getattr(self,'specFileName',None):
            return None
        self.readerLockGivenUp=False
        lk=self.workbookLock()
        if not lk.writable and lk.try_again():          # the same file opened again, after giving it up
            self.workbookCache=None
            self.updateReadOnlyLight()
        return lk

    def workbookLock(self,path=None):
        """The lock of the workbook at ``path`` (the open SPEC file's): taken
        when the SPEC file is opened (takeReaderLockAtOpen), or else the first
        time the workbook is needed; released when another workbook is
        needed."""
        path=path or self.workbookPath()
        lk=getattr(self,'readerLock',None)
        if lk is not None and lk.path==path+readerlock.LOCK_SUFFIX:
            return lk
        self.releaseReaderLock()
        lk=readerlock.ReaderLock(path)
        lk.acquire()
        self.readerLock=lk
        self.readerLockTimer.start()
        self.updateReadOnlyLight()
        if not lk.writable:
            if 'reason' in (lk.holder or {}):
                self.notify('The workbook cannot be saved here: %s. Results, notes and masks are shown but not saved '
                            '(tried again every %d s).' % (lk.holder['reason'],int(readerlock.REFRESH_S)),title='Workbook')
            else:
                self.notify('This workbook is open in another reader: %s. Results, notes and masks are shown but not '
                            'saved here until it closes or gives up its write access (tried again every %d s; File > '
                            'Ask for the workbook\'s write access asks it to).' % (self._lockWho(lk),int(readerlock.REFRESH_S)),
                            title='Workbook')
        return lk

    def readerLockText(self):
        """Why this reader does not save, for messages: the lock's own
        description, or that the user gave the write access up."""
        lk=getattr(self,'readerLock',None)
        if lk is None:
            return 'no workbook lock'
        if not lk.writable and getattr(self,'readerLockGivenUp',False):
            return 'read-only: you gave up the write access'
        return lk.describe()

    def readerLockTick(self):
        """Every REFRESH_S: keep the lock alive and look for a request to
        release it, or try again for it (not after the user gave it up). A
        change either way is said, and the workbook is opened again as it
        now is."""
        lk=getattr(self,'readerLock',None)
        if lk is None:
            return
        was=lk.writable
        if was:
            now=lk.refresh()
        elif getattr(self,'readerLockGivenUp',False):
            now=False
        else:
            now=lk.try_again()
        if bool(now)!=bool(was):
            self.workbookCache=None
            self.updateReadOnlyLight()
            if now:
                self.notify('The other reader closed this workbook or gave up its write access: this reader saves to '
                            'it again.',title='Workbook',level='info')
            else:
                self.notify('Another reader took this workbook: %s. Nothing more is saved here.' % self._lockWho(lk),
                            title='Workbook')
        if now:
            self.checkReleaseRequest()

    @staticmethod
    def _lockWho(lk):
        """The lock's description without its 'read-only: ' prefix, for a
        sentence that says so already."""
        text=lk.describe()
        return text[len('read-only: '):] if text.startswith('read-only: ') else text

    @staticmethod
    def _readerName(d):
        d=d or {}
        return '%s on %s' % (d.get('user') or 'another reader',d.get('host') or 'another computer')

    def checkReleaseRequest(self):
        """The holder: another reader asked for the write access
        (readerlock.request_release). Said once per request, in the Messages
        pane and in a box that does not stop the work, with Release (give it
        up) and Keep (the request is removed)."""
        lk=getattr(self,'readerLock',None)
        req=lk.release_requested() if lk is not None else None
        if not req:
            return None
        key=(req.get('token'),req.get('asked'))
        if key==self.releaseRequestShown:
            return req
        self.releaseRequestShown=key
        who=self._readerName(req)
        note=(': "%s"' % req['note']) if req.get('note') else ''
        self.notify('%s asks for the write access to this workbook%s. Release gives it to them (this reader then saves '
                    'nothing); Keep says no. File > Give up the workbook\'s write access does the same as Release.'
                    % (who,note),title='Workbook')
        box=QMessageBox(QMessageBox.Question,'Workbook','%s asks for the write access to this workbook%s.' % (who,note),
                        parent=self)
        box.setObjectName('releaseRequestBox')
        rel=box.addButton('Release',QMessageBox.AcceptRole)
        keep=box.addButton('Keep',QMessageBox.RejectRole)
        rel.setToolTip('Give up the write access: the other reader takes it within %d s, and this reader saves nothing.'
                       % int(readerlock.REFRESH_S))
        keep.setToolTip('Keep saving here; the request is removed.')
        box.setWindowModality(Qt.NonModal)
        box.buttonClicked.connect(lambda b,r=rel: self.giveUpWriteAccess() if b is r else self.keepWriteAccess())
        self.releaseRequestBox=box
        box.show()
        return req

    def closeReleaseRequestBox(self):
        box,self.releaseRequestBox=getattr(self,'releaseRequestBox',None),None
        if box is not None:
            try:
                box.close()
            except RuntimeError:
                pass

    def giveUpWriteAccess(self):
        """File > Give up the workbook's write access (the owner's one click):
        pending automatic saves are written first, then the lock is removed;
        this reader shows the yellow light and does not take the lock back by
        itself."""
        lk=getattr(self,'readerLock',None)
        self.closeReleaseRequestBox()
        if lk is None or not lk.writable:
            return False
        if getattr(self,'autoSavePending',None):
            self.flushAutoSave()
        lk.release()
        self.readerLockGivenUp=True
        self.workbookCache=None
        self.updateReadOnlyLight()
        self.notify('You gave up the write access to this workbook: results, notes and masks are no longer saved here. '
                    'File > Ask for the workbook\'s write access takes it back.',title='Workbook',level='info')
        return True

    def keepWriteAccess(self):
        lk=getattr(self,'readerLock',None)
        self.closeReleaseRequestBox()
        if lk is not None:
            lk.decline_request()
        self.notify('Kept the write access to this workbook; the request was removed.',title='Workbook',level='info')

    def askWriteAccess(self):
        """File > Ask for the workbook's write access: take it when free, else
        ask its holder (readerlock.request_release) and take it once given up
        (the timer)."""
        if not getattr(self,'specFileName',None):
            self.notify('Open a SPEC file first.',title='Workbook')
            return False
        lk=getattr(self,'readerLock',None) or self.workbookLock()
        self.readerLockGivenUp=False
        if lk.writable or lk.try_again():
            self.workbookCache=None
            self.updateReadOnlyLight()
            self.notify('This reader writes the workbook.',title='Workbook',level='info')
            return True
        self.updateReadOnlyLight()
        h=lk.holder or {}
        if 'reason' in h:
            self.notify('The workbook cannot be saved here: %s.' % h['reason'],title='Workbook')
            return False
        if lk.request_release():
            self.notify('Asked %s for the write access to this workbook. This reader takes it once they give it up '
                        '(tried every %d s).' % (self._readerName(h),int(readerlock.REFRESH_S)),title='Workbook',
                        level='info')
        else:
            self.notify('The request could not be written beside the workbook (%s).' % lk.request_path,title='Workbook')
        return False

    def updateReadOnlyLight(self):
        lab=getattr(self,'readOnlyLight',None)
        if lab is None:
            return
        lk=getattr(self,'readerLock',None)
        ro=lk is not None and not lk.writable
        lab.setVisible(ro)
        if ro and getattr(self,'readerLockGivenUp',False):
            tip=('You gave up the write access to %s: results, notes and masks are shown but not saved. Right-click, '
                 'or File > Ask for the workbook\'s write access, to take it back (D1).'
                 % os.path.basename(lk.path[:-len(readerlock.LOCK_SUFFIX)]))
        elif ro:
            text=lk.describe()
            tip=('%s. Results, notes and masks are shown but not saved to %s; the reader tries again every %d s and says '
                 'when it saves again. Right-click to ask for the write access (D1).'
                 % (text[:1].upper()+text[1:],os.path.basename(lk.path[:-len(readerlock.LOCK_SUFFIX)]),
                    int(readerlock.REFRESH_S)))
        else:
            tip=''
        lab.setToolTip(tip)
        for name,on in (('actionGiveUpWriteAccess',lk is not None and lk.writable),('actionAskWriteAccess',ro)):
            act=getattr(self.ui,name,None)
            if act is not None:
                act.setEnabled(bool(on))

    def releaseReaderLock(self):
        lk=getattr(self,'readerLock',None)
        if lk is not None:
            try:
                lk.release()
            except OSError as e:
                self.log.info('lock not released: %s',e)
        self.readerLock=None
        self.readerLockGivenUp=False
        self.releaseRequestShown=None
        self.closeReleaseRequestBox()
        timer=getattr(self,'readerLockTimer',None)
        if timer is not None:
            timer.stop()
        self.updateReadOnlyLight()

    BACKGROUND_ROWS=4      # the background list's height when the window opens (the owner, 2026-11-30, #295)

    def showEvent(self,event):
        self.giveBackBorrowed()         # #884: any path that shows this window gets its borrowed pages back first
        super().showEvent(event)
        if not getattr(self,'leftPanelSized',False):
            self.leftPanelSized=True
            self.ui.splitter.splitterMoved.connect(self.leftPanelDragged)
            kept=self.keptSplitterSizes(self.ui.splitter)
            if kept:                    # #585: the lists' heights kept from a drag before; then as dragged (#434)
                self.leftPanelDraggedByUser=True
                self.ui.splitter.setSizes(kept)
                for k,f in enumerate((1,1,0)):
                    self.ui.splitter.setStretchFactor(k,f)
            else:
                self.sizeLeftPanel()
            sp=self.ui.splitter_3
            kept=self.keptSplitterSizes(sp)
            total=sum(sp.sizes())
            if kept and total>kept[0]:  # the sidebar as wide as kept (not in proportion), the tabs the rest
                sp.setSizes([kept[0],total-kept[0]])

    def resizeEvent(self,event):
        super().resizeEvent(event)
        # #434: until the user drags the left panel's splitter, its proportions follow the window (a first show
        # at a small size, then maximised, left the lists unequal: the scan panel's minimum had taken over)
        if getattr(self,'leftPanelSized',False) and not getattr(self,'leftPanelDraggedByUser',False):
            self.sizeLeftPanel()

    def leftPanelDragged(self,*_):
        self.leftPanelDraggedByUser=True

    def sizeLeftPanel(self):
        """The left panel's splitter when the window first opens: the background section (its button row, a
        list BACKGROUND_ROWS text rows high, Select All) at its own height, the scan list and the frame list
        sharing the rest equally (#434, the owner, 2026-12-03: the scan list the most height, about a third of the
        sidebar, the frame list about as much; before, the frame list took all the rest). The splitter can still
        be dragged; when the window grows, both lists grow (stretch)."""
        sp=self.ui.splitter
        bg=self.ui.backgroundListWidget
        if sp.count()!=3 or sp.widget(2) is not bg.parentWidget():
            return
        bg.addItem('X')
        row=max(bg.sizeHintForRow(0),bg.fontMetrics().height())
        bg.takeItem(0)
        want=self.BACKGROUND_ROWS*row+2*bg.frameWidth()+2
        panel=sp.widget(2)
        extra=panel.sizeHint().height()-bg.sizeHint().height()       # its button and Select All rows, margins
        sizes=sp.sizes()
        total=sum(sizes)
        new_bg=max(0,want+extra)
        # the two lists equally high (#434): each panel's own rows of labels and buttons (its minimum less its
        # list's) added to its list's share, so that the lists, not the panels, are equal
        extra=[max(0,sp.widget(k).minimumSizeHint().height()-lw.minimumSizeHint().height())
               for k,lw in ((0,self.ui.scanListWidget),(1,self.ui.imageListWidget))]
        lists=max(0,total-new_bg-sum(extra))
        sp.setSizes([lists-lists//2+extra[0],lists//2+extra[1],new_bg])
        for k,f in enumerate((1,1,0)):
            sp.setStretchFactor(k,f)

    def closeEvent(self,event):
        self.closingNow=True
        try:
            # the flip: its Experiment layout closes first, so the layout's own closeEvent runs (unless it has run
            # since the layout was last shown); the layout does not close this window again (closingNow)
            lay=getattr(self,'experimentLayoutsWindow',None)
            if lay is not None and not getattr(lay,'closedSinceShown',False):
                try:
                    lay.close()
                except RuntimeError:          # its C++ side gone
                    pass
            self.closeWork(event)
        finally:
            self.closingNow=False

    def closeWork(self,event):
        task=(getattr(self,'backgroundTasks',None) or {}).get(self.COMPARE_LABEL)
        if task is not None and not task.done:          # #636: Compare presets ends at once, nothing kept
            self.mcaCompareClosing=True                 # its Cancelled then posts nothing to the closing window
            (task.kill if hasattr(task,'kill') else task.cancel)()
        prev=getattr(getattr(self,'mcaFitSetup',None),'previews',None)
        if prev is not None:                            # #738 Task 7a: a preview's series fit in flight stops
            prev.cancel()
        self.mcaPartnerDrop()           # #743: the Fit check's partner worker, if any, is ended and its result dropped
        self.mcaCheckLaterDrop()        # #743 step 3: and the Fit check's redraws still to come are not made
        self.specWarmDrop()             # #743 step 4: the SPEC file's reading ahead, if any, dropped, its timer stopped
        self.refRunDrop()               # #864: the run's median under way, if any, stopped, its poll ended
        self.mcaCheckForward=False
        if getattr(self,'refBoot',None) is not None:     # #374: the Ref Patch's bootstrap, then its automatic save
            self.refWaitForErrors()
            self.flushAutoSave()
        # #828 (b): the MCA spectra count job, its process ended; after the automatic save, which takes its counts
        # (scanPointsKnown: what is left of the job, not every file counted again here; Cancel on its wait counts the
        # saved series' files only, m04a d2)
        self.mcaCountDrop()
        self.endRemakePool()            # the remakes' pool: its idle workers end now
        self.flushSplitterSizes()       # #585: a drag's sizes not yet written
        self.releaseReaderLock()        # D1: the next reader to open the workbook writes it
        super().closeEvent(event)

    def saveWorkbook(self,wb):
        with heartbeat.section('Save: workbook written to disk (openpyxl)'):
            wb.save()
        self.workbookCache=(wb.path,os.path.getmtime(wb.path),wb)
        with heartbeat.section('Save: timeline cache cleared'):
            self.timelineBookCache().clear()                     # #477: the timeline's saved results read again

    def isShownItem(self,kind,item):
        """Whether a saved item is what a display shows (a reflectivity's 'R',
        not its 'R/RF'; the other kinds have one item, but for the sum's rows saved beside Combined, the main
        result, #739 step 9: ``settings['beside']``)."""
        if kind=='fluorescence' and (item.get('settings') or {}).get('beside'):
            return False
        return kind!='reflectivity' or item.get('label')=='R'

    def showRemade(self,kind,res,nid):
        """Put a remade result (lss_core objects from the worker) into the
        window and redraw the display that showed the old one (owner,
        2026-11-22); not saved again (it is stored already)."""
        self.suppressAutoSave=True
        try:
            if kind=='reflectivity' and getattr(self,'refpatchindex',0)!=0:
                self.refOutputUsed=res.settings.get('output','averaged')   # #379: what the recipe gave
                self.refOutputCD=getattr(res,'output_covdata',None)
                self.refData=[list(r[:3]) for r in np.asarray(res.patched,float)]
                self.updateRefPlotData()
            elif kind=='fluorescence':
                self.mcaIntData=[list(r) for r in res.rows]
                self.mcaLiveRowsAnew()              # #743: a Fit lines stopped after this gives way to them (B1)
                self.noteMcaIntOrigin(None)         # remade from a recipe: pairs with no per-element result
                self.forgetMcaElements()        # a remade sum has new points: the elements are of the old ones
                self.updateMcaIntPlot()
            elif kind=='burn test' and getattr(self,'uipdburn',None) is not None and self.uipdburn.isVisible():
                self.burnResult=res
                self.plotBurnTrends(res)
                self.uipdburn.burnResultLabel.setText(self.burnShortText(res))
                self.uipdburn.burnResultLabel.setToolTip(self.burnLongText(res))
            elif kind=='gid map' and getattr(self,'pilGIDshow',0)==1:
                self.pilGIDXAxs,self.pilGIDYAxs,self.pilGIDData,self.pilGIDDataErr=res.x,res.y,res.data,res.err
                self.gidLevels=list(res.levels)
                if res.info:
                    self.gidPinholeInfo,self.gidJoinInfo=res.info.get('levels'),res.info.get('join')
                # #448: a remade map's error parts are known only for a pinhole one (as gidPatch sets it); before,
                # the flag was left from the last patch, and a sum then took every faint cell's one count
                self.gidPinholeMap=bool(getattr(getattr(res,'params',None),'pinhole',False)) and bool(res.info)
                self.gidShowMap()
            else:
                return
            self.shownResults[kind]=nid
            self.ui.statusBar.showMessage('Live: the %s shown is now %s' % (kind,nid),8000)
            self.compareChanged()
        finally:
            self.suppressAutoSave=False

    def autoSave(self,which):
        """Save what a reduction has just made into the workbook (owner,
        2026-11-22: "make saving in the excel file automatic once a
        reduction/processing has been carried through"); Preferences >
        Saving turns it off. ``which``: 'ref', 'cut', 'mca', 'gid', 'burn'."""
        if not bool(self.prefs.get('auto_save',True)) or not getattr(self,'specFileName',None):
            return
        handler={'ref':self.saveRefToWorkbook,'cut':self.saveCutsToWorkbook,'mca':self.saveMcaToWorkbook,
                 'gid':self.saveGIDToWorkbook,'burn':self.saveBurnToWorkbook}[which]
        self.autoSaving=True
        try:
            with heartbeat.section('Save: automatic save (%s)' % which):
                handler()
        except Exception as e:                  # saving must never break the reduction it follows
            self.log.info('automatic save (%s) failed: %s',which,e)
        finally:
            self.autoSaving=False

    def saveNotice(self,text):
        """A save handler's "nothing to save" message: silent when saving automatically."""
        if not getattr(self,'autoSaving',False):
            self.messageBox(text)

    def checkStaleResults(self):
        """After the SPEC file is read or updated: saved results whose series
        has changed since (more scans, another status) are marked stale in
        the workbook, with a message. The step towards live updates (F1–F5).
        #828 (b): not made while a count is unknown (scanPointsPending: the opening's count job under way), and made
        when the counts land (mcaCountLand). mark_stale writes every row's whole reason, the points' part with the
        rest, so a check without the counts would clear a 'points' mark it cannot judge; waiting here would bring the
        opening's freeze back. Unknown counts with no job to bring them (review L4) are counted here first
        (mcaCountsOnDemand), as before."""
        if self.scanPointsPending() and not self.mcaCountsOnDemand():
            self.log.info('stale check left until the MCA spectra counts land')
            return
        try:
            path=self.workbookPath()
        except Exception:
            return
        if not os.path.exists(path):
            return
        try:
            wb=self.openWorkbook()
            before={r['id']:r.get('stale') for r in wb.results()}
            stale=wb.mark_stale(getattr(self,'seriesAll',[]),getattr(self,'scanPoints',None))
            after={r['id']:r.get('stale') for r in wb.results()}
            if after!=before:
                self.saveWorkbook(wb)
        except Exception as e:
            self.workbookCache=None
            self.log.info('workbook %s not checked: %s',path,e)
            return
        new={k:v for k,v in stale.items() if before.get(k)!=v}
        if new and self.liveOn():
            self.remakeStale(wb,new)
        elif new:
            self.notify('%d saved result(s) in %s are out of date: %s' % (
                len(new),os.path.basename(path),'; '.join('%s: %s' % kv for kv in sorted(new.items()))),
                title='Workbook',level='info')

    def reductionSettings(self):
        """The settings that shape reduced data, for the workbook."""
        out={}
        try:
            out['absorber']=str(self.absorberModel())
        except Exception:
            pass
        out['monitor_gain']=bool(getattr(self,'monitorGain',False))
        out['per_photon']=bool(getattr(self,'monitorPhotons',False))
        out['error_model']=str(getattr(self.errorModel,'budget',False) and 'budget' or 'legacy')
        out['counting_scale']=float(getattr(self.errorModel,'counting_scale',1.0))
        out['excess_fraction']=float(getattr(self.errorModel,'excess_fraction',0.0))
        try:                                  # #145: the monitor model too, so a reopened file gets it back
            from dataclasses import asdict as _asdict
            out['monitor_model']=_asdict(self.errorModel.monitor)
        except Exception:
            pass
        try:
            from dataclasses import asdict
            out['gid']=asdict(self.gidParams)
        except Exception:
            pass
        return out

    def windowSettings(self):
        """Every setting the workbook keeps for a SPEC file (#145), as {section: {key: value}}."""
        out={'peak_fit':peaks.options_to_dict(self.peakFitOptions),
             'mca_fit':self.mcaFitOptionsDict(),
             'mca_preset':self.mcaPresetSettings(),
             'reduction':self.reductionSettings(),
             'reflectivity':self.reflectivityFieldSettings()}
        if self.prefs.get('mca_elements',False):
            out['mca_elements']=self.mcaElementsSettings()      # #570
        return out

    RESTORED_SECTIONS=('peak_fit','mca_fit','mca_preset','reduction','reflectivity')
    RESTORE_LABELS={'error_model':'error model','counting_scale':'counting scale','excess_fraction':'excess fraction','monitor_gain':'Monc gain','per_photon':'per photon',
                    'absorber':'absorber factor','bg_offset':'background offset','slit':'ROI size','qc':'Qc',
                    'qoff':'Qoff','norm_factor_on':'norm factor on','norm_factor':'norm factor'}

    def restoreWorkbookSettings(self):
        """#145, the owner (2026-11-27, "Restore, list what changed"): opening a SPEC file applies the settings its
        workbook recorded at the last save (fit options, the reduction's absorber factor, Monc gain and per-photon
        mode, error and monitor model, GID parameters, the Reflectivity fields), and one message lists those that
        differed, old -> new. The preference 'restore_workbook_settings' turns it off. Returns the changes."""
        if not bool(self.prefs.get('restore_workbook_settings',True)) or not getattr(self,'specFileName',None):
            return []
        saved={k:v for k,v in workbookmod.read_settings(self.workbookPath()).items() if k in self.RESTORED_SECTIONS or (k=='mca_elements' and self.prefs.get('mca_elements',False))}
        if not saved:
            return []
        unitsNote=''
        if isinstance(saved.get('mca_fit'),dict):       # keV; energies saved in the tab's eV read as eV (2026-12-08)
            o,unitsNote=self.mcaFitOptionsFromSaved(saved['mca_fit'],self.mcaFitOptions)
            saved['mca_fit']=dict(peaks.options_to_dict(o),x_units='keV')
        if isinstance(saved.get('mca_preset'),dict) and isinstance(saved['mca_preset'].get('json'),dict):
            # the workbook reader decodes a JSON text in a cell: back to the text the window compares and applies
            saved['mca_preset']=dict(saved['mca_preset'],json=mcapresets.to_json(mcapresets.validate(saved['mca_preset']['json'])[0]))
        changes=workbookmod.settings_changes(self.windowSettings(),saved)
        def same_preset(c):         # the same preset reached two ways (legacy or drop-down, the note apart) is no change
            if c[0]!='mca_preset':
                return False
            try:
                return mcapresets.same(mcapresets.from_json(c[2]),mcapresets.from_json(c[3]))
            except (TypeError,ValueError,AttributeError):
                return False
        changes=[c for c in changes if not same_preset(c)]
        changes.sort(key=lambda c:c[0]=='mca_preset')      # last (stable): the preset wins over the options before it
        if not changes:
            return []
        done,skipped=[],[]
        self.restoringSettings=True
        try:
            for sec,key,old,new in changes:
                try:
                    ok=self.applySetting(sec,key,new,saved[sec])
                except Exception as e:
                    ok=False
                    reader_log.get_logger().info('restore %s.%s: %s' % (sec,key,e))
                (done if ok else skipped).append((sec,key,old,new))
        finally:
            self.restoringSettings=False
        k_tab,unit=self.mcaTabScale(),self.mcaUnitName()

        def show(v,s='',k=''):
            if s=='mca_fit' and k in self.MCA_FIT_ENERGIES and v is not None:     # in the tab's units, as typed
                try:
                    if k=='x_range':
                        return '%g:%g %s' % (float(v[0])*k_tab,float(v[1])*k_tab,unit)
                    if k=='centres':
                        return '[%s]' % ', '.join('%g %s' % (float(t)*k_tab,unit) for t in v)
                    return '%g %s' % (float(v)*k_tab,unit)
                except (TypeError,ValueError,IndexError):
                    pass
            if s=='mca_preset':
                try:
                    return mcapresets.summary(mcapresets.from_json(v))
                except (TypeError,ValueError):
                    pass
            return ('%g' % v) if isinstance(v,float) else str(v)
        if done:
            self.notify('Settings restored from this file\'s workbook (%s): %s.%s' % (
                os.path.basename(self.workbookPath()),
                '; '.join('%s %s -> %s' % (self.RESTORE_LABELS.get(k,k.replace('_',' ')),show(o,s,k),show(n,s,k))
                          for s,k,o,n in done),
                (' Not restored: %s.' % ', '.join(k for s,k,o,n in skipped)) if skipped else ''),
                title='Workbook',level='info')
            if unitsNote and any(s=='mca_fit' for s,k,o,n in done):
                self.notify('Workbook: %s.' % unitsNote,title='Workbook',level='info')
        dlg=getattr(self,'cutFitDialog',None)
        if dlg is not None:                 # an open options dialog shows what was restored
            dlg.refreshFields()
        self.mcaFitSetupRefresh()           # and the MCA's Fit setup sub-tab (#738)
        return done

    def applySetting(self,sec,key,value,section):
        """Apply one saved setting (restoreWorkbookSettings); False when it cannot be applied here."""
        u=self.ui
        if sec=='peak_fit':
            self.peakFitOptions=peaks.options_from_dict(section,self.peakFitOptions)
            return True
        if sec=='mca_fit':
            self.mcaFitOptions=peaks.options_from_dict(section,self.mcaFitOptions)
            self.mcaPresetSync()            # the preset follows, its base kept: "(modified)" where it differs
            return True
        if sec=='mca_preset':
            return self.mcaPresetRestore(value)
        if sec=='mca_elements':
            self.applyMcaElementsSettings(section)
            return True
        if sec=='reflectivity':
            if key=='norm_factor_on':
                u.refNormFacCheckBox.setChecked(bool(value))
            else:
                box={'bg_offset':u.refBGOffLineEdit,'slit':u.refSlitLineEdit,'qc':u.refQcLineEdit,
                     'qoff':u.refQoffLineEdit,'norm_factor':u.refNormLineEdit}.get(key)
                if box is None:
                    return False
                box.setText(('%g' % value) if isinstance(value,float) else str(value))
            return True
        # reduction
        if key=='absorber':
            try:
                value=float(value)
            except (TypeError,ValueError):
                return False                  # the calibrated foils: chosen in Preferences, not restored here
            if self.absFacEnergyCheckBox.isChecked():
                return False                  # "from E": the scans' energy sets it
            u.AbsFacLineEdit.setText('%g' % value)
            return True
        if key in ('monitor_gain','per_photon'):
            gain=bool(section.get('monitor_gain',self.monitorGain))
            photons=bool(section.get('per_photon',self.monitorPhotons))
            self.setMonitorMode(gain or photons,photons)
            return True
        if key in ('error_model','counting_scale','excess_fraction') or key.startswith('monitor_model.'):
            mm=dict(section.get('monitor_model') or {})
            if mm.get('kind') in ('gaussian','student_t','counting'):
                self.monitorKindComboBox.setCurrentIndex(('gaussian','student_t','counting').index(mm['kind']))
            for name,e in self.errorFields.items():
                if name in mm:
                    v=float(mm[name])*(100 if name in ('sigma','sigma_scan') else 1)
                    e.setText(repr(v))
            # a workbook saved before 2026-11-28 has no counting scale: its budget errors were not scaled
            self.countingScaleLineEdit.setText(repr(float(section.get('counting_scale',1.0))))
            # nor, before 2026-12-08 (#457), an excess fraction: none was added
            self.excessFractionLineEdit.setText(repr(100.0*float(section.get('excess_fraction',0.0))))
            self.errorModeComboBox.setCurrentIndex(1 if section.get('error_model')=='budget' else 0)
            self.setErrorModel()
            return True
        if key.startswith('gid.'):
            from dataclasses import fields as _fields
            names={f.name for f in _fields(gidmod.GIDParams)}
            g=dict(section.get('gid') or {})
            if g and 'distance' not in g:          # saved before #483 (2026-12-06): the header distance then
                for k,v in gidmod.BEFORE_483.items():
                    g.setdefault(k,v)
            if g and 'beam_levels' not in g:       # saved before #500 (2026-12-07): each level its own light
                for k,v in gidmod.BEFORE_500.items():
                    g.setdefault(k,v)
            self.gidParams=gidmod.GIDParams(**{k:v for k,v in g.items() if k in names})
            return True
        return False

    def recipe(self,builder):
        """The lss_core call that remakes a saved result (the Script pane's
        text with 'result' as the output name), or '' when there is none."""
        try:
            text=builder('result')
        except Exception:
            return ''
        return text if text and not text.lstrip().startswith('#') else ''

    def curveScript(self,scan,xc,yc,nc,fit):
        """The lss_core call for one saved SpecPlot curve (#145): exp.curve, with the window's monitor options."""
        kw=[]
        if nc:
            kw.append('monitor=%r' % nc)
            if self.monitorGain and str(nc).lower()=='monc':
                kw.append('per_photon=True' if self.monitorPhotons else 'monitor_gain=True')
            elif str(nc).lower()=='monc':
                kw.append('monitor_gain=False')     # scripts apply the gain by default since 2026-12-01 (#333)
        if fit:
            kw.append('fit=True')
        return 'curve = exp.curve(%d, %r, %r%s)' % (int(scan),xc,yc,''.join(', '+k for k in kw))

    def saveSpecToWorkbook(self):
        if len(self.selectedScanNums)==0 or str(self.ui.spXComboBox.currentText())=='':
            self.saveNotice('Please select a scan with data to save first!')
            return
        xc,yc=(str(c.currentText()) for c in (self.ui.spXComboBox,self.ui.spYComboBox))
        nc=self.specNormColumn()
        norm=self.ui.spNCheckBox.checkState()!=0
        items=[]
        for i in self.selectedScanNums:
            d=self.specData[i]
            if xc not in d or yc not in d or (norm and nc not in d):
                continue
            x,y=np.asarray(d[xc],float),np.asarray(d[yc],float)
            yerr=np.sqrt(np.abs(y))
            cols=[xc,yc,'d'+yc]
            if norm:
                n=np.asarray(d[nc],float)
                g=self.monitorGainFactor(i,nc)
                yerr=np.sqrt(np.abs(y)/n**2+y**2/n**3)*g
                y=y/n*g
                cols=[xc,'%s/%s' % (yc,nc),'d(%s/%s)' % (yc,nc)]
            fits=[('%s vs %s' % (yc,xc),self.specFit)] if i==self.selectedScanNums[-1] and getattr(self,'specFit',None) is not None else []
            items.append(dict(scans=[i],data=np.column_stack([x,y,yerr]),columns=cols,label='%s vs %s%s' % (yc,xc,' / '+nc if norm else ''),
                              fits=fits,settings=dict(x=xc,y=yc,monitor=nc if norm else None),
                              recipe=self.recipe(lambda name,i=i,f=bool(fits):self.curveScript(i,xc,yc,nc if norm else None,f))))
        self.saveToWorkbook('scan',items,auto=getattr(self,'autoSaving',False))

    def exportOptions(self):
        """The export options from the Preferences (the .ort's owner)."""
        return dict(owner_name=self.prefs.get('orso_owner_name',''),
                    owner_affiliation=self.prefs.get('orso_owner_affiliation',''))

    def recordExport(self,wb,rec,done):
        """#286: the export ``done`` recorded in the workbook (a Saved row of kind 'export'); quiet."""
        from lss_core import export as exportmod
        if wb is None or not rec.rid:
            return None
        try:
            rid=exportmod.record_step(wb,rec,done,self.exportOptions())
            self.saveWorkbook(wb)
            return rid
        except Exception as e:
            self.workbookCache=None
            self.log.info('export not recorded in the workbook: %s',e,exc_info=True)
            return None

    # ---- #287 (the owner, 2026-11-30): File > Export all..., the saved results into extracted_data ----

    def initExportAll(self):
        from PyQt5.QtWidgets import QAction
        act=QAction('Export all...',self)
        act.setObjectName('actionExportAll')
        addendumtip.tip(act,'Writes the workbook\'s saved results to files in the formats you tick, into extracted_data beside the SPEC file.',
                        'main.export-all')
        self.ui.menuFile.insertAction(getattr(self.ui,'actionPreferences',None) or self.ui.actionQuit,act)
        act.triggered.connect(self.exportAll)
        self.ui.actionExportAll=act

    def exportAll(self):
        """File > Export all...: choose saved results and formats (exportall.ExportAllDialog), then export them
        (exportAllRun)."""
        from lss_core import export as exportmod
        from exportall import ExportAllDialog
        from PyQt5.QtWidgets import QDialog
        spec=getattr(self,'specFileName',None)
        title='Export all'
        if not spec:
            self.notify('Open a SPEC file first: Export all writes the results saved in its workbook.',title=title)
            return
        if not os.path.exists(self.workbookPath()):
            self.notify('Nothing is saved for %s yet (no workbook %s): reduce something, and it is saved, or press '
                        'Save.' % (os.path.basename(spec),os.path.basename(self.workbookPath())),title=title)
            return
        try:
            rows=exportmod.exportable(self.openWorkbook())
        except Exception as e:
            self.workbookCache=None
            self.notify('The workbook %s could not be read: %s' % (self.workbookPath(),e),title=title)
            return
        if not rows:
            self.notify('Nothing to export: the workbook %s holds no saved result.' % os.path.basename(self.workbookPath()),
                        title=title)
            return
        shown=str((getattr(self,'shownResults',None) or {}).get('reflectivity') or '')
        want=self.prefs.get('export_all_formats') or ['ref','rrf','txt']
        dialog=ExportAllDialog(rows,shown,want,exportmod.extracted_folder(spec),self)
        self.exportAllDialog=dialog
        if dialog.exec_()==QDialog.Accepted:
            self.exportAllRun(dialog.chosen(),dialog.formats())

    def exportAllRun(self,rids,formats):
        """Export the saved results ``rids`` as ``formats`` into extracted_data (lss_core.export.export_all): a
        message per result, one for a folder made, the exports recorded in the workbook (not when it is read-only),
        and the script line."""
        from lss_core import export as exportmod
        title='Export all'
        spec=self.specFileName
        self.setPreference('export_all_formats',list(formats))
        try:
            wb=self.openWorkbook()
            ro=bool(getattr(wb,'read_only',False))
            folder,made,dones=exportmod.export_all(wb,list(rids),tuple(formats),None,spec,self.exportOptions(),
                                                   record=not ro,save=False)
            if not ro and any(d.recorded for d in dones):
                self.saveWorkbook(wb)
        except Exception as e:
            self.workbookCache=None
            self.log.info('Export all failed: %s',e,exc_info=True)
            self.notify('Export all failed: %s' % e,title=title)
            return []
        if made:
            self.notify('Made the folder %s beside the SPEC file, for Export all.' % folder,title=title,level='info')
        for d in dones:
            self.notify(d.text(),title=title,level='warning' if d.missing and not d.files else 'info')
        if ro:
            self.notify('The exports were not recorded in the workbook: %s.' % self.readerLockText(),title=title,
                        level='info')
        self.scriptLine('from lss_core import export, workbook\n'
                        'export.export_all(workbook.Workbook(%r), %r, %r, spec_file=exp.specfile)'
                        % (self.workbookPath(),list(rids),tuple(formats)))
        return dones

    def saveCutsToWorkbook(self):
        curves=self.cutCurves()
        if not curves:
            self.saveNotice('Make a line cut first.')
            return
        cd=self.cutData
        keys=[-1] if isinstance(cd,dict) and -1 in cd else ([i for i in getattr(self,'selectedPilFramesNums',[]) if isinstance(cd,dict) and i in cd])
        fits={label:groups for label,groups in self.cutFitResults}
        direction=str(self.ui.pilCutDirComboBox.currentText())
        settings=dict(direction=direction,range=str(self.ui.pilIntRangeLineEdit.text()),axes=str(self.ui.pilAxesComboBox.currentText()))
        dists={label:d for (label,_),d in zip(self.cutFitResults,self.cutFitDistances())}   # #503: the S4 distance's σ
        items=[]
        recipe='' if curves[0][0]=='GID cut' else self.recipe(self.cutScript)
        gidcut=None
        if curves[0][0]=='GID cut' and self.pilGISAXSshow==0 and self.ui.pilCutDirComboBox.currentIndex() in (0,1):
            try:                    # the GID map's recipe and the cut of it (#145; lss_core.gid.cut_script)
                lo,hi=(float(t) for t in str(self.ui.pilIntRangeLineEdit.text()).split(':'))
                base=self.recipe(lambda name:self.gidScript(name,'Q'))
                if base:
                    gidcut=(base,cuts.DIRECTIONS[self.ui.pilCutDirComboBox.currentIndex()],lo,hi)
                    recipe=gidmod.cut_script(*gidcut)
            except ValueError:
                recipe=''
        if recipe and fits and getattr(self,'cutFitOptionsUsed',None) is not None:   # remade live with its fit (#145)
            recipe=(gidmod.cut_script(*gidcut,fit=self.cutFitOptionsUsed) if gidcut else          # #503
                    'from lss_core.fitcore import peaks\n'+recipe+'\nfits = cut.fit(peaks.%r)' % (self.cutFitOptionsUsed,))
        for k,(label,x,y,sg,scale) in enumerate(curves):
            if label=='GID cut':
                scans=sorted({int(n) for lv in getattr(self,'gidLevels',[]) for n in lv[1]})
            else:
                key=keys[k] if k<len(keys) else None
                frames=getattr(self,'selectedPilFramesNums',[]) if key==-1 else ([key] if key is not None else [])
                scans=sorted({int(self.pilScanNum[i]) for i in frames})
            # one item builder for GID and line cuts (lss_core.gid.cut_item): label, columns, settings, fits and
            # the fits' S4 distance σ where some peak has one
            items.append(dict(gidmod.cut_item(scans,direction,settings['range'],np.column_stack([x,y,sg]),
                                              axes=settings['axes'],fits=fits.get(label),
                                              distance=dists.get(label),label=label),recipe=recipe))
        self.saveToWorkbook('gid cut' if curves[0][0]=='GID cut' else 'line cut',items,auto=getattr(self,'autoSaving',False))

    def saveMcaSpectraToWorkbook(self):
        """The selected MCA spectra (normalised, as Export writes them) into the
        workbook, one result each (F95 B9: the spectra get a Save)."""
        sel=list(getattr(self,'selectedMcaScanNums',[]) or [])
        spectra=getattr(self,'nomMcaData',{}) or {}
        items=[]
        for i in sel:
            d=spectra.get(i) if isinstance(spectra,dict) else (spectra[i] if i<len(spectra) else None)
            if d is None:
                continue
            it=self.ui.imageListWidget.item(i)
            scan=itemScan(it)
            items.append(dict(scans=[scan],data=np.asarray(d,float)[:,:3],columns=['energy','I','dI'],
                              label='spectrum %s' % ' '.join(itemLabels(it)),
                              settings=dict(command=str(getattr(self,'command','')))))
        if not items:
            self.saveNotice('Select MCA spectra first.')
            return
        self.saveToWorkbook('fluorescence',items)

    def savePlotToWorkbook(self):
        """The Plot tab's selected files, as read, into the workbook (kind
        'other', labelled by file name, tied to no scan; F95 B9)."""
        rows=list(getattr(self,'selectedplotfiles_rows',[]) or [])
        items=[]
        for r in rows:
            path=str(self.plotfiles[r])
            try:
                d=np.atleast_2d(np.loadtxt(path,comments='#'))
            except (OSError,ValueError) as e:
                self.notify('%s not saved: %s' % (os.path.basename(path),e),title='Save')
                continue
            items.append(dict(scans=[],data=d[:,:workbookmod.MAX_VALUES],columns=['c%d' % (k+1) for k in range(min(d.shape[1],workbookmod.MAX_VALUES))],
                              label=os.path.basename(path),settings=dict(file=path)))
        if not items:
            self.saveNotice('Select files on the Plot tab first.')
            return
        self.saveToWorkbook('other',items)

    def saveMcaToWorkbook(self):
        rows=getattr(self,'mcaIntData',None)
        if rows is None or not len(rows):     # a merge leaves an array: no truth value
            self.saveNotice('Sum or fit the fluorescence first (Sum All or Fit lines).')
            return
        scans=sorted(int(n) for n in self.selectedScanNums)
        fits=[]
        if self.mcaLineFits is not None:
            ref,each,nums=self.mcaLineFits
            fits=[('sum of %d spectra' % len(each),ref)]+[('frame %d' % (n+1),r) for n,r in zip(nums,each)]
        cols=['frame','Qz','energy','I','dI']+(['I_xeray','dI_xeray'] if len(rows[0])>=7 else [])   # F110
        settings=dict(command=str(getattr(self,'command','')))
        main=self.mcaMainLine()
        if main:                    # #739 step 9: which result the rows are
            settings['main']=main
        with heartbeat.section('Save: fluorescence item and its recipe built'):
            items=[dict(scans=scans,data=np.asarray(rows,float),columns=cols,
                        label=str(getattr(self,'command','')),fits=fits,settings=settings,
                        recipe=self.recipe(self.fluorescenceScript))]       # Fit lines too (#145)
        sums=getattr(self,'mcaSumRows',None)
        if getattr(self,'mcaMainCombined',False) and sums is not None and len(sums)!=len(rows):
            # the review's M3: said, not dropped silently
            self.notify("Save: the sum's rows are not saved beside Combined: the rows were merged or a row deleted "
                        "since Fit lines, so they no longer pair. Fit lines again to save both.",title='Save',
                        level='info')
        if getattr(self,'mcaMainCombined',False) and sums is not None and len(sums)==len(rows):
            # Combined is the main result: the sum's rows are saved beside it (both always saved, #736's A)
            with heartbeat.section("Save: the sum's item beside Combined and its recipe built"):
                items.append(dict(scans=scans,data=np.asarray(sums,float),columns=cols,
                                  label=str(getattr(self,'command',''))+" -- the sum's fit (not the main result)",
                                  fits=fits,settings=dict(command=str(getattr(self,'command','')),beside=True,
                                                          main="the sum's fit, beside the main result"),
                                  recipe=self.recipe(lambda name:self.fluorescenceScript(name,sum_rows=True))))
        ids=self.saveToWorkbook('fluorescence',items,auto=getattr(self,'autoSaving',False))
        if (self.prefs.get('mca_elements',False) and self.mcaElementsPaired() is not None
                and (ids or getattr(self,'autoSaving',False))):
            self.saveMcaElementsToWorkbook(scans,note=getattr(self,'lastSaveNote','') or '')

    def saveGIDToWorkbook(self):
        if getattr(self,'pilGIDData',None) is None or not getattr(self,'gidLevels',None):
            self.saveNotice('Patch a GID map first.')
            return
        scans=sorted({int(n) for lv in self.gidLevels for n in lv[1]})
        from dataclasses import asdict
        settings=asdict(self.gidParams)
        bg=self.gidBackgroundScript() if len(self.ui.backgroundListWidget.selectedItems())>0 else None
        if bg is not None:   # #469: what was taken out, and how (#466: a map saved before #466 differs)
            settings['background']=dict(keywords=', '.join(bg[0]),
                                        method='raw counts minus factor x M/(a gain) x B, variance N + k^2 sigma_B^2 '
                                               '(#466; a map saved before #466 took the normalised difference as counts)')
        items=[dict(scans=scans,map_xyz=(self.pilGIDXAxs,self.pilGIDYAxs,self.pilGIDData,self.pilGIDDataErr),
                    label='2theta, beta (deg)',settings=settings,
                    recipe=self.recipe(lambda name:self.gidScript(name,'Q')))]
        self.saveToWorkbook('gid map',items,auto=getattr(self,'autoSaving',False))

    # tools that fit one series kind (owner, 2026-11-23, Q-UI-A10: grey out, with a tooltip saying what is needed)
    TOOL_KINDS={'pilRefPushButton':'reflectivity','pilRefPatchPushButton':'reflectivity','gidPatchPushButton':'gid',
                'gidComboBox':'gid','pilBurnPushButton':'burn'}
    TOOL_NEEDS={'reflectivity':'a reflectivity series','gid':'a GID series','burn':'a burn scan'}

    def selectionKind(self):
        """The one series kind of the selected scans (alignment scans aside), or None when unknown or mixed."""
        where=getattr(self,'seriesWhere',{}) or {}
        nums=list(getattr(self,'selectedScanNums',[]) or [])
        if not nums or not all(n in where for n in nums):
            return None
        kinds={where[n][2] for n in nums}
        kinds.discard('alignment')
        return kinds.pop() if len(kinds)==1 else None

    # ---- F60 (owner, 2026-11-18; #336): offer the reduction that fits the selected scans ----

    NEXT_STEPS={'reflectivity':('Ref Patch','pilRefPatchPushButton'),'gid':('GID Patch','gidPatchPushButton'),
                'burn':('Burn test','pilBurnPushButton'),'xfntr':('Fit lines','mcaFitLinesPushButton')}

    def initNextStep(self):
        """The "next step" button under the scan list (F60): it names the reduction that fits the selected
        series and does what that reduction's own button does; hidden when the kind is unknown or mixed."""
        from PyQt5.QtWidgets import QPushButton
        b=QPushButton('',self)
        b.setObjectName('nextStepPushButton')
        b.setStyleSheet('text-align: left; padding: 2px 6px;')
        sp=b.sizePolicy()
        sp.setRetainSizeWhenHidden(True)    # its room is kept: the scan list does not jump when it shows
        b.setSizePolicy(sp)
        b.setVisible(False)
        b.clicked.connect(self.nextStepClicked)
        lay=self._layoutHolding(self.ui.scanListWidget)
        if lay is not None:
            lay.insertWidget(lay.indexOf(self.ui.scanListWidget)+1,b)
        self.nextStepPushButton=b

    def nextStepTarget(self):
        """(label, the button it presses, the series) for the selected scans, or None."""
        kind=self.selectionKind()
        step=self.NEXT_STEPS.get(kind)
        if step is None:
            return None
        w=getattr(self.ui,step[1],None) or getattr(self,step[1],None)
        if w is None:
            return None
        where=getattr(self,'seriesWhere',{}) or {}
        nums=[n for n in (getattr(self,'selectedScanNums',[]) or []) if n in where and where[n][2]!='alignment']
        series=where[nums[0]][0] if nums else None
        return step[0],w,series

    def updateNextStep(self):
        b=getattr(self,'nextStepPushButton',None)
        if b is None:
            return
        target=self.nextStepTarget()
        if target is None:
            b.setVisible(False)
            return
        label,w,series=target
        nums=sorted(int(n) for n in self.selectedScanNums)
        b.setText('▸ %s   S# %s' % (label,scanRanges(nums)))
        how=('guessed by the reader from the scans\' commands' if getattr(series,'inferred',False)
             else 'named by its #U Series line')
        status=str(getattr(series,'status','') or '').replace('_',' ')
        why=getattr(series,'why','')
        b.setToolTip('Offered because the selected scans are a %s series (%s, %s; status %s%s). A click does what '
                     '"%s" does, on these scans; nothing runs by itself (F60).%s'
                     % (self.selectionKind(),getattr(series,'id','?'),how,status or '?',' — '+why if why else '',
                        w.text() if hasattr(w,'text') else label,
                        '' if w.isEnabled() else ' Its button is greyed out now: %s' % w.toolTip()))
        b.setEnabled(w.isEnabled())
        b.setVisible(True)

    def nextStepClicked(self):
        target=self.nextStepTarget()
        if target is None:
            return
        label,w,_series=target
        if label=='Fit lines' and getattr(self.ui,'mcaTab',None) is not None:
            self.ui.PlotWidget.setCurrentWidget(self.ui.mcaTab)
        w.click()

    def updateToolAvailability(self):
        """Grey out the Pilatus tools that do not fit the selected series kind, saying why in the tooltip.
        Only when the kind is known and one of reflectivity, GID, burn or GISAXS; otherwise all stay enabled,
        so a wrong or missing guess never blocks an action."""
        kind=self.selectionKind()
        restrict=kind in ('reflectivity','gid','burn','gisaxs')
        for name,fits in self.TOOL_KINDS.items():
            w=getattr(self.ui,name,None) or getattr(self,name,None)
            if w is None:
                continue
            key=w.property('addendum')            # a control with an Addendum entry keeps its pointer (M11)
            if w.property('baseToolTip') is None:
                w.setProperty('baseToolTip',addendumtip.short_part(w.toolTip(),bool(key)))
            base=str(w.property('baseToolTip') or '')
            ok=(not restrict) or kind==fits
            w.setEnabled(ok)
            text=base if ok else 'Greyed out: the selected scans are a %s series; this needs %s. %s' % (
                kind,self.TOOL_NEEDS[fits],base)
            if key:
                addendumtip.tip(w,text,str(key))
            else:
                w.setToolTip(text)
        self.updateNextStep()

    def ctrlClicked(self):
        """True when Ctrl is held: a Ctrl+click runs an action's other path once (F86)."""
        from PyQt5.QtWidgets import QApplication
        return bool(QApplication.keyboardModifiers() & Qt.ControlModifier)

    def applyMcaFitMode(self):
        """The MCA tab's fit buttons for the Reduction options' choice (F86; owner, 2026-11-23: one Fit
        action per tab, the switch picks; nothing removed)."""
        legacy=bool(self.prefs.get('mca_fit_legacy',False))
        for b in (self.ui.mcaFitPushButton,self.ui.mcaFitAllPushButton,self.ui.mcaAcceptPushButton):
            b.setVisible(legacy)
        tab=getattr(self,'mcaFitSetup',None)
        for fl in (getattr(self,'mcaFitLinesPushButton',None),tab.fitLinesButton if tab is not None else None):
            if fl is not None:
                fl.setText('Fit (legacy)' if legacy else 'Fit lines')
        for w in (tab,getattr(self,'mcaDataStrip',None)):     # unlocked: Fit lines ended or was stopped (#743)
            if w is not None and w.locked():
                w.set_locked(None)

    MCA_FIT_LOCKED='fitting… (Stop to change)'

    def mcaFitLock(self,on=True):
        """While Fit lines runs, its buttons read "Stop fitting" and the Fit setup sub-tab and the Data strip are greyed,
        saying so (the owner's answer on #743, 2026-12-17: locked until it ends); applyMcaFitMode, in Fit lines'
        ``finally``, gives them back. The rest of the window stays usable."""
        tab=getattr(self,'mcaFitSetup',None)
        if on:
            for fl in (getattr(self,'mcaFitLinesPushButton',None),tab.fitLinesButton if tab is not None else None):
                if fl is not None:
                    fl.setText('Stop fitting')
        for w in (tab,getattr(self,'mcaDataStrip',None)):
            if w is not None:
                w.set_locked(self.MCA_FIT_LOCKED if on else None)

    def mcaFitAction(self):
        """Fit lines, or the legacy fit when the Reduction options say so; Ctrl+click: the other, once. While Fit
        lines runs the button reads "Stop fitting" and stops it (owner, 2026-12-08: "There doesn't seem to be a 'stop
        fitting' button anywhere")."""
        task=(getattr(self,'backgroundTasks',None) or {}).get('Fit lines')
        if task is not None and not task.done:
            show=self.mcaLiveRunning()
            if show is not None:
                self.mcaLiveStop(show)  # #743 (e): the points drawn when Stop came stay; no later one is drawn
            task.cancel()
            return
        legacy=bool(self.prefs.get('mca_fit_legacy',False))
        if self.ctrlClicked():
            legacy=not legacy
            self.notify('Ctrl+click: this fit uses the %s (Reduction options: %s).'
                        % ('legacy Fit dialog' if legacy else 'line fit',
                           'legacy' if self.prefs.get('mca_fit_legacy',False) else 'line fit'),title='Fit',level='info')
        return self.mcaPeakFit() if legacy else self.mcaFitLines()

    def mcaNoiseSet(self,lo=None):
        """True where the user has set the detector noise of the Fit lines options (fluorescence.noise_was_set:
        the options' 'noise_set', or, for options kept before that key existed, a noise other than the default)
        (moved to lss_core.fitlines, #399)."""
        return fitlines.noise_set(self.mcaLineOptions() if lo is None else lo)

    def mcaExperimentType(self,nums):
        """(experiment type, why) of the selected spectra for the recommender's table (fitbench phase 6) (moved to
        lss_core.fitlines, #399)."""
        return fitlines.experiment_type([self.mcaPar.get(n,{}) for n in nums])     # a spectrum not read: Qz not known

    def restoreMcaListToolTip(self):
        """Put back the MCA data list's own tooltip (a Fit lines chosen from the conditions appends its choice
        to it) and return it; called wherever the list is refilled."""
        lw=self.ui.mcaDataListWidget
        if lw.property('baseToolTip') is None:
            lw.setProperty('baseToolTip',lw.toolTip())
        base=str(lw.property('baseToolTip') or '')
        lw.setToolTip(base)
        return base

    MCA_WIDTH_SKIPPED=fitlines.WIDTH_SKIPPED      # moved to lss_core.fitlines (#399)

    def mcaWidthCheck(self,nums):
        """'' or what the channel-width test (lss_core.fitcore.mca_checks.channel_width_pattern) says of spectra
        ``nums`` (#458): made once, on the sum of their raw counts (it needs raw counts, and the spectra on show may
        be normalised), the channels numbered from the file's first, as the energies are
        (lss_core.experiment.width_check; skipped without raw counts, lss_core.fitlines.raw_width_check, the experiment
        layout's rule too). Said when it finds a period or refuses; the fit is not changed. The whole result is kept
        in ``mcaWidthResult`` (None when the test was not made)."""
        self.mcaWidthResult=None
        try:
            datas=[self.mcaData[n] for n in nums]
            par=self.mcaPar[nums[0]]
        except (KeyError,TypeError,IndexError):          # no spectra or no parameters: no raw counts
            return ''
        said,self.mcaWidthResult=fitlines.raw_width_check(datas,par)
        return said

    def mcaLinesPlan(self,nums,data,width=('',None),pileup=None):
        """Fit lines' plan (lss_core.fitlines.plan) of spectra ``nums`` (``data``: their mcaKeV) from the window's
        settings now: Fit lines' own, and the compare view's (#636 §4), so that both fit the same way. ``width``: what
        mcaWidthCheck said and its result (Fit lines'), or ('', None) for none. ``pileup``: the pile-up factors
        (fitlines.pileup_for, #421, the pile-up correction of the Xspress3X) Fit lines passes; the compare view passes
        none (the factor scales every preset alike). Raises fitlines.Refused (a ValueError) when the spectra do not
        share one energy axis. Each spectrum's beam energy goes with it (fitlines.pars_beams with its scan's
        wavelength and counts, #658), for the reader's gate on the held scatter (the plan's engine options, after
        #809)."""
        pars=[self.mcaPar[n] for n in nums]
        sof=getattr(self,'mcaScanOf',{})
        beams=fitlines.pars_beams(pars,self.mcaWavelengths(nums),[getattr(self,'mcaData',{}).get(n) for n in nums],
                                  [sof.get(n) for n in nums])
        return fitlines.plan(data,pars,self.mcaFitOptions,
                             typed_range=self.ui.mcaRanLineEdit.text(),k=self.mcaTabScale(),unit=self.mcaUnitName(),
                             line_opts=self.mcaLineOptions(),poisson=self.mcaFitPoisson(),
                             beam=self.mcaBeamEnergy(nums),
                             recommended=bool(self.prefs.get('mca_fit_recommended',False)),
                             width=width,elements_extra=self.mcaPresetExtra(),preset=self.mcaPreset,pileup=pileup,
                             beams=beams,rate_ents=self.mcaPileupEnts(nums),rate_elements=list(self.mcaChannels()) or None)

    @heartbeat.run          # #743: a run of the heartbeat (views.heartbeat), when it is on
    def mcaFitLines(self):
        """Fit lines (mcaFitLinesRun). If it raises, a live display left in place (a run that ended without a result
        and had not been dropped) is dropped and the result pane redrawn from the results, before the error goes on
        (#743). Where that drop fails too, it is logged and the first error is the one raised (the final review's
        M4)."""
        try:
            return self.mcaFitLinesRun()
        except BaseException:
            try:
                self.mcaLiveClear(redraw=True)
            except Exception:
                self.log.exception('Fit lines: the live display could not be dropped after an error')
            raise

    def mcaFitLinesRun(self):
        """Fit the selected spectra's line two ways (F110, owner 2026-11-26, revised the same day): the
        reader's Poisson fit (lss_core.fitcore.peaks.fit_series: the width from the sum, Si escapes stripped), the
        default and the value plotted, merged and exported, and XeRay beside it with its error
        (lss_core.fitcore.fluorescence.fit_line_series). The ``heartbeat.section`` blocks only measure (#743)."""
        nums=list(getattr(self,'selectedMcaScanNums',[]) or [])
        if not nums or not all(n in self.nomMcaData for n in nums):
            self.messageBox('Select and plot MCA spectra first.')
            return
        listed=len(nums)                                # the selection, for the recipe's "every spectrum" (#145)
        with heartbeat.section('Fit lines: monitor rule'):
            gone=self.mcaDoubtApply('Fit lines')        # #621: the spectra the monitor rule leaves out
        nums=[n for n in nums if n not in gone]
        if not nums:
            self.notify('Fit lines: the monitor rule left out every selected spectrum (Preferences > Monitor doubt).',
                        title='Fit lines')
            return
        data=[self.mcaKeV(n) for n in nums]             # the fits count in keV
        with heartbeat.section('Fit lines: width check'):
            width=self.mcaWidthCheck(nums)              # #458: kept in mcaWidthResult, as before
        self.mcaPresetSync()                            # a script-set mcaFitOptions must not leave a stale preset name
        with heartbeat.section('Fit lines: pile-up factors'):
            pu,pwords=fitlines.pileup_for(self.mcaPileupEnts(nums),self.mcaLineOptions(),
                                          list(self.mcaChannels()) or None,
                                          times_s=self.mcaPileupTimes(nums))     # #728: the per-scan check's drift term
        try:
            with heartbeat.section('Fit lines: plan'):
                plan=self.mcaLinesPlan(nums,data,(width,self.mcaWidthResult),pileup=pu)
        except fitlines.Refused as e:
            self.messageBox(str(e))
            return
        if pwords:                                      # #421: on, but these spectra cannot be corrected, and why
            self.notify(pwords,title='Fit lines',level='warning')
        for text,level in plan.notices:
            self.notify(text,title='Fit lines',level=level)
        with heartbeat.section('Fit lines: Fit check brought forward'):
            self.mcaShowFitCheck(later=True)     # owner, 2026-12-08: on show while the fits run, then played
        both=None
        with heartbeat.section('Fit lines: element spectra'):
            eplan=self.mcaElementsPlan(nums)     # #570: the elements, fitted once the sum is fitted and drawn
            spectra=dt=None
            if eplan is not None:
                spectra=self.mcaElementsSeries(nums,*eplan)
                dt=fitlines.elements_dt_factors(eplan[0],sorted(spectra))
                if not spectra:
                    self.notify(fitlines.NO_ELEMENT_SPECTRA,title='Fit lines',level='info')
                    eplan=None
        with heartbeat.section('Fit lines: Fit setup and Data strip locked'):
            self.mcaFitLock(True)                 # "Stop fitting": mcaFitAction stops it (owner, 2026-12-08)
        eopts=(fitlines.elements_options(plan,dt,fitlines.elements_beams(eplan[0],self.mcaWavelengths(nums)))
               if eplan is not None else None)
        try:
            with heartbeat.section('Fit lines: live start (Fit check redrawn)'):
                # each fit drawn as it comes (owner, 2026-12-08); every display point by point (#743); with the
                # recommended fit, each method tried, then the chosen one at the landing (#743 (d), m743d)
                self.mcaLiveStart(nums,elements=sorted(spectra) if spectra else (),recommended=plan.recommended)
            # #739 step 9: the one entry's first half (fitcore.model.fit_sum), the plan's decisions as its options
            both=self.runInBackground('Fit lines',plan.job(),plan.data,plan.options,process=True,   # #398
                                      on_partial=self.mcaLiveFits,
                                      **plan.engine_kwargs(live=True,spectra=spectra,element_options=eopts))
            if both is statusprogress.BUSY:
                return
        except progressmod.Cancelled:
            show=self.mcaLiveStopped()      # #743 (e): what was drawn stays, marked; nothing is written
            self.notify(fitlines.STOPPED if show is None else fitlines.STOPPED_AT % (show.stopped,show.n),
                        title='Fit lines',level='info')
            return
        except (procjob.JobFailed,)+fitlines.FAILURES as e:
            self.mcaLiveClear(redraw=True,pages=False)      # #743: a failure wins over a Stop pressed before: no mark
            self.log.info('Fit lines: the fitting process failed' if isinstance(e,procjob.JobFailed) else
                          'Fit lines failed',exc_info=True)
            self.notify(fitlines.failure_text(plan,e),title='Fit lines')
            return
        finally:
            with heartbeat.section('Fit lines: unlocked, live display ended'):
                self.applyMcaFitMode()                # the button reads Fit lines again
                self.mcaLiveEnd(redraw=not isinstance(both,dict))     # stopped or failed: the Fit check as it was
        with heartbeat.section('Fit lines: outcome (rows, command, notices)'):
            out=fitlines.outcome(plan,both,nums,[self.mcaPar[n] for n in nums],self.selectedScanNums)
        with heartbeat.section('Fit lines: list tooltip'):
            base=self.restoreMcaListToolTip()
            if out.tooltip:                 # the choice and why, then what the list always says
                self.ui.mcaDataListWidget.setToolTip(out.tooltip+('\n\n'+base if base else ''))
        if out.empty:
            self.mcaLiveClear(redraw=True)
            self.notify(out.empty,title='Fit lines')
            return
        with heartbeat.section('Fit lines: the result kept'):
            self.mcaIntData=out.rows
            self.mcaLiveLandSum(eplan is not None)     # #743: from now on these rows are drawn as results
            self.noteMcaIntOrigin()
            self.forgetMcaElements()
            self.ui.mcaDataListWidget.clear()
            lo,hi=plan.options.x_range if plan.options.x_range is not None else (float(data[0][:,0].min()),
                                                                                 float(data[0][:,0].max()))
            self.mcaSumScript=(sorted(int(n) for n in self.selectedScanNums),float(lo),float(hi),
                               listed==self.ui.imageListWidget.count())         # a recipe: remade live (#145)
            self.mcaDoubtUsed=self.mcaDoubtJudged     # #621: the rule these rows were made with, for the recipe
            self.mcaLinesFit=out.lines_fit
            if eplan is None:            # #739 step 9: no element to fit after the sum: the main result named now
                fitlines.name_main(both,plan,plan.data)
            self.mcaMainResult=both      # its 'main' (named above, or by the elements' stage) names the files' result
            self.mcaMainCombined=False   # the rows are the sum's until the elements' stage makes Combined's the main
            self.mcaMainWhy=''           # why Combined, asked, was not written (fitlines.MAIN_NOT_WRITTEN), or ''
            self.mcaLineLimits=out.limits
            self.mcaLineWidthErr=out.width_err
            self.mcaLinePileup=out.pileup           # #421: the correction applied to these rows, or None (_flu_pileup.txt)
            self.mcaLimitsRows=self.mcaIntData
            self.mcaLineFallback=out.fallback
            self.mcaMerges=[]
            self.mcaLineFits=(out.ref,out.each,nums) if out.each else None
            self.mcaLineJ=out.j
            self.mcaXeRayFits=(out.xeray,nums)
        with heartbeat.section('Fit lines: PyMca beside'):
            self.mcaPymca=self.mcaPymcaFit(data,both,plan.options)
        self.keepMcaRange()
        # #743 step 3: the result list and the spectra each redrew the Fit check too; held, it is redrawn once, later
        try:
            with self.mcaCheckHolding():
                with heartbeat.section('Fit lines: result list and pane (updateMcaInt)'):
                    self.updateMcaInt()
                with heartbeat.section('Fit lines: fit curves made'):
                    self.mcaFitCurves=self.mcaFitCurvesOf(nums,out.each,out.xeray)
                try:
                    with heartbeat.section('Fit lines: spectra redrawn'):
                        self.redrawMcaKeepingView()
                except Exception:
                    self.log.exception('Fit lines: the fits were not drawn')
        except Exception:
            self.mcaCheckChangedLater()     # a failure in the held block: the Fit check redrawn all the same, not played
            raise
        # #743: the partner areas asked for now wait for the per-element stage that follows (mcaPartnerHeld)
        self.mcaPartnerHeld='the per-element fits' if eplan is not None else None
        with heartbeat.section('Fit lines: Fit check redrawn and played'):
            # #354: the Fit check shows each fit as it comes in; #743 step 3: redrawn and played in a later pass, while
            # these fits are still the ones kept
            self.mcaCheckChangedLater(play=True,current=lambda fits=self.mcaLineFits,rows=self.mcaIntData:
                                      self.mcaLineFits is fits and self.mcaIntData is rows)
        self.command=out.command
        for text,level in out.notices:
            self.notify(text,title='Fit lines',level=level)
        why=fitlines.remake_refusal(out.lines_fit)       # the review's B2: no recipe for another model's rows
        if why:
            self.notify('Fit lines: %s: these rows are not scripted, and Live does not remake them.' % why,
                        title='Fit lines',level='info')
        tab=getattr(self,'mcaFitSetup',None)
        if tab is not None:
            with heartbeat.section('Fit lines: Fit setup result and model line'):
                tab.set_result(self.mcaFitSummary())
                self.mcaFitSetupResolved(plan.engine_options(),both)     # #738: the model line, as the run resolved it
            # #738 Task 7a: Fit lines' fit becomes the previews' (their ghosts: what it replaced), filed now under what
            # it fitted (its plan and spectra), so that a later selection never takes it for its own
            with heartbeat.section('Fit lines: previews take the fit'):
                tab.previews.set_fitted(both,plan,self.mcaPreviewSeries(nums))
        if eplan is not None:        # #570: the sum is fitted and drawn; now the elements (owner, 2026-12-10)
            self.mcaFitElementsAfterSum(nums,spectra,data,eopts,both,plan.recommended,pileup=plan.pileup,
                                        po=plan.engine_options())

    # the plan's words left off the model line: the rate blur's (mcaelements_fit.preset_options decides it with the
    # points' rates). Since #824 the plan's words on the held scatter are the gate's own, with the points' beams
    # (Plan.engine_options); mcapresets.model_line says them in the elements' part (ELEMENTS_SCATTER_WORDS)
    MCA_ELEMENTS_WORDS=('the rate blur',)

    def mcaFitSetupResolved(self,po,both=None,elements=None):
        """The Fit setup sub-tab's model line from what a Fit lines run used (#738's manual, fix round): ``po``, the
        plan's ``presets.PresetOptions`` (None: no fit, "no fit yet"), with the run's words (``both['words']``: the
        preset's and the engine's, the main result's among them once the elements are in). The sum's part is the
        plan's. The elements' part is ``elements``, the ``ElementsOptions`` their fit used, after the per-element fit;
        before it (or with no element fitted) none is said, unless the run fitted the elements itself (``both``'s
        'elements', the 'per-element' model). The rate blur's words (``MCA_ELEMENTS_WORDS``) are left out; the gate's
        words on the held scatter are said in the elements' part (``mcapresets.model_line``), so not before it."""
        tab=getattr(self,'mcaFitSetup',None)
        if tab is None:
            return
        if po is not None:
            words=(both or {}).get('words')
            words=list(po.words if words is None else words)
            if elements is None and (both or {}).get('elements') is None:
                po=po._replace(elements=None)
            elif elements is not None:
                po=po._replace(elements=elements)
            po=po._replace(words=[w for w in words if not str(w).startswith(self.MCA_ELEMENTS_WORDS)])
        tab.set_resolved(po)

    def mcaFitElementsAfterSum(self,*args,**kwargs):
        """Fit lines' second job (mcaFitElementsAfterSumRun). #743 ruling 2: however it ends (landed, stopped,
        failed, busy, dropped), the Fit check's play of the landed sum that waited for it starts (mcaCheckPlayRelease)."""
        try:
            return self.mcaFitElementsAfterSumRun(*args,**kwargs)
        finally:
            self.mcaCheckPlayRelease()

    def mcaFitElementsAfterSumRun(self,nums,spectra,data,options,both,recommended=False,pileup=None,po=None):
        """Fit lines' second job (#570; owner, 2026-12-10: "do the individual fits after the sum and sum fit results
        plotting"): the fit code's per-element fits of spectra ``nums``, run once the sum is fitted and drawn, from the
        sum's own result ``both`` (the sum is not fitted again). The button reads "Stop fitting" again and stops only
        this stage: the sum stays. Its results are drawn when they come, and only if the rows they go with are still
        the ones on show (another Sum All or a merge meanwhile: they are dropped, and said). Fit lines' automatic
        save comes after this stage, so the elements are saved with the sum. Since #739 step 9 the stage is the one
        entry's second half (fitcore.model.fit_rest, procjob.fit_elements_job; ``po``: the plan's engine_options),
        which also names the main result in ``both`` (fitlines.take_main). The ``heartbeat.section`` blocks only
        measure (#743)."""
        rows=self.mcaIntData
        key=self.mcaElementsKeyOf(nums)
        self.notify(fitlines.ELEMENTS_START % len(spectra),title='Fit lines',level='info')
        with heartbeat.section('Fit lines: Fit setup and Data strip locked'):
            self.mcaFitLock(True)
        show=self.mcaLiveRunning()      # #743: the elements' stage drawn live (after the recommender's too, (d))
        try:
            efit=self.runInBackground('Fit lines',procjob.fit_elements_job,spectra,data,options,sum_result=both,
                                      po=po,named=True,process=True,
                                      on_partial=self.mcaLiveFits if show is not None else None,
                                      live=show is not None,pileup=pileup if show is not None else None)
        except progressmod.Cancelled:
            # #743 (e) and ruling 1 (main man's reading of the owner's words, 2026-12-20): the elements drawn stay,
            # marked; none of them is written, and the sum is saved by the save that follows Fit lines (or kept)
            show=self.mcaLiveStopped()
            self.mcaMainNotWritten(both,'stopped')
            word=self.mcaSumSavedWord()
            self.notify(fitlines.ELEMENTS_STOPPED_AT % (show.stopped,show.n,word) if show is not None else
                        fitlines.ELEMENTS_STOPPED_NO_COUNT % word,title='Fit lines',level='info')
            return
        except (procjob.JobFailed,)+fitlines.FAILURES as e:
            self.mcaLiveClear(redraw=True)
            self.mcaMainNotWritten(both,'failed')
            self.log.info('Fit lines: the per-element fit failed',exc_info=True)
            self.notify(fitlines.elements_failed_text(e),title='Fit lines')
            return
        finally:
            self.mcaPartnerHeld=None                  # #743: the partner areas' worker may start now
            with heartbeat.section('Fit lines, elements: unlocked'):
                self.applyMcaFitMode()                # the button reads Fit lines again
        if efit is statusprogress.BUSY:
            self.mcaLiveClear(redraw=True)  # #743: no elements' stage ran; nothing more will come to the live display
            return
        rest,efit=efit,efit['elements'] if isinstance(efit,dict) else efit
        if self.mcaIntData is not rows or self.mcaElementsKeyOf(nums)!=key:
            self.mcaLiveClear(redraw=True)
            self.mcaMainNotWritten(both,'dropped')
            self.notify(fitlines.ELEMENTS_DROPPED,title='Fit lines',level='info')
            return
        with heartbeat.section('Fit lines, elements: rows'):
            edata=self.mcaElementsRows(efit,nums,pileup=pileup)[1]      # the one place that reads an ElementsFit
        if edata is None:
            self.mcaLiveClear(redraw=True)
            self.mcaMainNotWritten(both,'failed')
            return
        self.mcaLiveClear()        # #743: the elements' results replace their live drawing
        with heartbeat.section('Fit lines, elements: main result'):
            fitlines.take_main(both,rest)            # #739 step 9: the main result named, once the elements are kept
            said=fitlines.elements_recommended_notice(both) if recommended else ''
            if said:                    # the review's M2: not where the recommender ran the engine for both
                self.notify(said,title='Fit lines',level='info')
            edata.key=key               # what they are of: drawn, saved and exported only while current
            self.mcaElementsData=edata
            if both.get('main')=='combined':     # #736's A, #739 step 9: Combined is the scan's main result
                self.mcaMainCombine(edata)
        tab=getattr(self,'mcaFitSetup',None)
        if tab is not None:         # #738 Task 7a: the previews' Element choice shows this fit
            with heartbeat.section('Fit lines, elements: previews take the fit'):
                tab.previews.set_fitted_elements(efit,options)
            if po is not None:      # #738: the model line again, with the elements' options and the main result's words
                with heartbeat.section('Fit lines, elements: model line'):
                    try:
                        from lss_core import mcaelements_fit
                        eo=mcaelements_fit.elements_options_of(spectra,data,options,both)
                    except Exception:   # the line only: the elements' options as the preset resolves them
                        self.log.info('Fit lines: the per-element options for the model line',exc_info=True)
                        eo=po.elements
                    self.mcaFitSetupResolved(po,both,elements=eo)
        self.mcaScanTau=None
        if pileup is not None:      # #421: this scan's own tau, a check beside the correction (the owner, 2026-12-16)
            with heartbeat.section("Fit lines, elements: the scan's own pile-up tau"):
                self.mcaScanTauRead(edata,efit,pileup)
        held=getattr(self,'mcaCheckPlayHeld',None)     # #743 ruling 2: the landing's redraws keep the waiting play
        try:
            with self.mcaCheckHolding():    # #743 step 3: the Fit check redrawn once (below), not by each of these
                with heartbeat.section('Fit lines, elements: result list and pane (updateMcaInt)'):
                    self.updateMcaInt()     # the list's tooltips (the fit code's words per point) and the result pane
                if self.mcaElementsViewOn() and self.mcaElementsView.get('show_elements') and getattr(self,'mcaDrawn',
                                                                                                        None):
                    with heartbeat.section('Fit lines, elements: spectra redrawn'):
                        self.mcaPlotSettings(view='keep')   # the picked point's elements on the spectra panel
        except Exception:
            self.mcaCheckChanged()          # a failure in the held block: the Fit check redrawn all the same
            raise
        with heartbeat.section('Fit lines, elements: Fit check redrawn'):
            # the Fit check's Elements page. #743 step 3: in this turn, not a later one: its result panel shows the rows,
            # which the elements' stage may have just made Combined's, and the list beside it shows them already
            self.mcaCheckChanged()
        self.mcaCheckPlayHeld=held          # released as mcaFitElementsAfterSum returns

    def mcaMainCombine(self,edata):
        """Combined, the elements' fits added, becomes the scan's main result (the preset's Main result, #736's A;
        #739 step 9): the result rows (drawn, listed, saved as 'fluorescence' and exported as _flu.txt) take its I and
        dI (fitlines.main_rows), XeRay's beside as before. The sum's rows are kept (``mcaSumRows``) and saved beside
        them in the workbook (saveMcaToWorkbook); its limits, width error and pile-up factors, which are the sum's,
        are not written for these rows. Their recipe remakes them through the one entry (#809 item 2)."""
        self.mcaSumRows=self.mcaIntData
        self.mcaIntData=fitlines.main_rows(self.mcaIntData,edata)
        self.mcaMainCombined=True

    def mcaExportSumBeside(self,stem):
        """Where Combined is the main result (mcaMainCombined), Export writes the sum's rows too, so that nothing is
        lost (the review's S3 of #739 step 9): ``<stem>_sum_flu.txt`` (x, I, dI, the sum's fit) and, as the sum gets
        them by default, its limits, width error and pile-up factors (their error from tau) as
        ``<stem>_sum_flu_limits.txt``, ``_width`` and ``_pileup``, while those are still the sum's rows (not after a
        merge or a deleted row). The paths written; [] otherwise."""
        sums=getattr(self,'mcaSumRows',None)
        if not getattr(self,'mcaMainCombined',False) or sums is None or len(sums)!=len(self.mcaIntData):
            return []
        col=min(self.ui.mcaXAxisComboBox.currentIndex(),2)
        x=('frame','qz','energy')[col]
        sstem=stem+'_sum'
        cmd=str(self.command)
        with open(sstem+'_flu.txt','w') as f:
            f.write('#'+cmd+'\n')
            f.write("#result: the sum's fit, beside the main result (Combined, in %s_flu.txt)\n" % os.path.basename(stem))
            for r in sums:
                f.write(str(r[col])+'\t'+str(r[3])+'\t'+str(r[4])+'\n')
        paths=[sstem+'_flu.txt']
        own=getattr(self,'mcaLimitsRows',None) is sums       # the companions belong to these rows
        lims=getattr(self,'mcaLineLimits',None)
        if own and lims and (getattr(self,'mcaLineFallback','') or any(
                not np.isfinite(sums[i][3]) for i in range(min(len(sums),len(lims[0]))))):
            fluorescence.save_flu_limits(sstem,sums,lims[0],lims[1],cmd,x=x)
            paths.append(sstem+'_flu_limits.txt')
        we=getattr(self,'mcaLineWidthErr',None)
        if own and we and len(sums) and len(we[0]):
            fluorescence.save_flu_width(sstem,sums,we[0],we[1],cmd,x=x)
            paths.append(sstem+'_flu_width.txt')
        pu=getattr(self,'mcaLinePileup',None)
        if own and pu is not None and len(pu.sum_factor)==len(sums):
            pileup.save_factors(sstem,sums,pu,cmd,x=x)
            paths.append(sstem+'_flu_pileup.txt')
        self.notify("Export: Combined, the main result, is in %s_flu.txt; the sum's rows%s are in %s."
                    % (os.path.basename(stem),' and their limits, width error or pile-up factors' if len(paths)>1 else '',
                       ', '.join(os.path.basename(p) for p in paths)),title='Export',level='info')
        return paths

    def mcaMainNotWritten(self,both,why):
        """The elements' stage gave no Combined (``why``: 'stopped', 'failed' or 'dropped'): the files' line says the
        sum's, and why, where these are still the rows of that Fit lines (the review's S1)."""
        if getattr(self,'mcaMainResult',None) is both:
            self.mcaMainWhy=why

    def mcaMainLine(self):
        """The files' line naming the result the rows hold after Fit lines (fitlines.main_line): Combined only where
        Combined's rows were written (mcaMainCombine), else the sum's, with why where Combined was asked; ''
        without Fit lines' rows."""
        both=getattr(self,'mcaMainResult',None)
        if not getattr(self,'mcaLinesFit',None) or not both:
            return ''
        return fitlines.main_line(both,'combined' if getattr(self,'mcaMainCombined',False) else 'sum',
                                  getattr(self,'mcaMainWhy',''))

    def mcaScanTauRead(self,edata,efit,pileup):
        """The scan's own tau (lss_core.pileup.scan_tau_for_fit) from the per-element fit ``efit`` as the fit made it
        (before the correction scales the areas) and the correction's rates, columns named by its ``elements`` (efit's
        ``each`` is keyed by detector element, so the order of either is no matter). Kept with ``edata`` (dropped
        with it), shown beside the Fit options' pile-up row, and said once in the Messages pane when flagged."""
        from lss_core import pileup as pileup_mod
        try:
            st=pileup_mod.scan_tau_for_fit(efit,pileup.rates,list(pileup.elements),tau_s=pileup.tau_s,
                                           sigma_tau_s=pileup.sigma_tau_s,rate_noise=pileup.rate_noise,   # #727
                                           times_s=getattr(pileup,'times_s',None))                       # #728
        except (ValueError,IndexError,KeyError,TypeError):
            self.log.info('Fit lines: the scan\'s own pile-up tau was not read',exc_info=True)
            return
        self.mcaScanTau=(edata,st)
        self.mcaFitSetupPileupRefresh()
        if st.flagged:
            self.notify('Fit lines, pile-up: '+st.text,title='Fit lines',level='warning')

    @staticmethod
    def mcaNoiseWords(both):
        """Fit lines' words in the command (and so in the files' header) for the detector noise it used (#459):
        measured from the run, or assumed (moved to lss_core.fitlines, #399)."""
        return fitlines.noise_words(both)

    MCA_FIT_CURVES=20       # Fit lines draws the fits of the first 20 spectra of each kind
    MCA_FIT_STYLE={         # (owner, 2026-12-01: "double the line width of the fitted function": 0.8 and 0.9 before)
        'reader':dict(color='k',linestyle='--',linewidth=1.6,name="reader's fit"),
        'xeray':dict(color='#d23',linestyle=':',linewidth=1.8,name='XeRay fit'),
    }

    def mcaFitCurvesOf(self,nums,each,xr):
        """Fit lines' curves, kept so that every redraw of the spectra draws them again (Plot options, the log and
        legend boxes; the owner, 2026-12-01: the fit vanished when a curve's width was changed): per spectrum n, the
        reader's fit (``each``) and XeRay's (``xr``), each over its window (``mcaFitAxis``), with the spectrum's values as
        fitted (energy, value, error: ``spectra``), so that a fit is drawn only on the spectrum it was made on."""
        curves=[]
        for kind,fits in (('reader',list(zip(nums,each or []))),
                          ('xeray',[(n,f) for n,f in zip(nums,xr) if f.ok])):
            k=self.mcaTabScale()
            for n,f in fits[:self.MCA_FIT_CURVES]:
                xx=self.mcaFitAxis(self.mcaKeV(n)[:,0],f.window)              # the fit's keV
                if len(xx):
                    curves.append((n,kind,xx*k,np.asarray(f.model(xx),float)))   # drawn on the tab's eV
        return dict(curves=curves,spectra={n:np.array(self.nomMcaData[n],float) for n in nums})

    @staticmethod
    def mcaEnergyScale(calibration):
        """The MCA tab's energy unit for a calibration, as a factor on the core's keV: 1000 (eV; the owner,
        2026-12-01: "We prefer to type in a range in eV"), or 1 for the channel axis (0, 1, 0: "Calib=" unticked)."""
        try:
            a,b,c=(float(v) for v in calibration)
        except (TypeError,ValueError):
            return 1000.0
        return 1.0 if (a,b,c)==(0.0,1.0,0.0) else 1000.0

    # The Fit options' energies, kept in keV, and the values of options saved without x_units read as eV (moved to
    # lss_core.fitlines, #399)
    MCA_FIT_ENERGIES=fitlines.ENERGIES
    MCA_FIT_EV_FROM=fitlines.EV_FROM

    @classmethod
    def mcaFitOptionsFromSaved(cls,saved,default):
        """FitOptions in keV from a saved 'mca_fit' dict (preferences or a workbook), and a note naming the
        energies read as eV ('' when none was) (moved to lss_core.fitlines, #399)."""
        return fitlines.options_from_saved(saved,default)

    def mcaFitOptionsDict(self):
        """The Fit options as saved (preferences, workbook): keV, and said so."""
        return dict(peaks.options_to_dict(self.mcaFitOptions),x_units='keV')

    def mcaUnitName(self):
        """The MCA tab's energy unit, as its axis: eV, or channels with the calibration off."""
        return 'eV' if self.mcaTabScale()==1000.0 else 'channels'

    def mcaDoubtApply(self,title):
        """#621: the spectra (their numbers in the list) the monitor rule (#601, the preference's settings) leaves
        out of a Sum All or Fit lines, judged as Experiment.fluorescence(monitor_doubt=) judges them: each scan's
        Monc against Monp, and the elastic of its spectra as on show (normalised: Experiment._elastic_witness) the
        detector's witness where every spectrum of the scan is on show (else Monc against Monp alone). Its notes go
        to Messages; ``mcaDoubtJudged`` holds the settings for the recipe (None: the rule failed). Where the
        spectra are not one per point of their scans nothing is judged, as the core then judges nothing either (its
        doubt_notes say so): the recipe still names the rule, and a remake leaves out nothing, as here."""
        self.mcaDoubtJudged=None
        s=prefs_store.monitor_doubt_mca(self.prefs)     # #738: the MCA's own level (the Data strip), else the window's
        by={}
        for i in sorted(getattr(self,'mcaScanOf',{}) or {}):
            by.setdefault(int(self.mcaScanOf[i]),[]).append(i)
        if not by:
            return set()
        try:
            with heartbeat.section('Monitor rule: the experiment (specExperiment)'):
                exp=self.specExperiment()
            if any(len(exp.scans[n].columns.get('Monc',()))!=len(ii) for n,ii in by.items()):
                self.log.info('%s: the monitor rule judges nothing: the spectra are not one per point of their '
                              'scans',title)
                self.mcaDoubtJudged=s
                return set()
            shown=getattr(self,'mcaKeVData',None) or {}
            wit={}
            with heartbeat.section('Monitor rule: the elastic witness'):
                for n,ii in by.items():
                    if all(i in shown for i in ii):
                        w=exp._elastic_witness(n,([self.mcaKeV(i) for i in ii],[self.mcaPar[i] for i in ii]))
                        if w is not None:
                            wit[n]=w
            with heartbeat.section('Monitor rule: monitor_doubt'):
                rep=exp.monitor_doubt(sorted(by),s,wit)
        except Exception as e:      # noqa: BLE001 (the sums go on without the rule, and the recipe says so)
            self.log.info('%s: the monitor rule not applied',title,exc_info=True)
            self.notify('%s: the monitor rule was not applied (%s).' % (title,e),title=title)
            return set()
        self.mcaDoubtJudged=s
        with heartbeat.section('Monitor rule: notes posted'):
            self.monitorDoubtNotes(title,rep)
        out=set(rep.left_out())
        return {i for n,ii in by.items() for j,i in enumerate(ii) if (n,j) in out}

    def mcaKeV(self,n):
        """Spectrum ``n`` as on show, with its energies in the core's keV (energy, value, error)."""
        d=(getattr(self,'mcaKeVData',None) or {}).get(n)
        if d is None:
            d=np.asarray(self.nomMcaData[n],float)*[1.0/self.mcaTabScale(),1.0,1.0]
        return np.array(d,float)

    def mcaTabScale(self):
        """The factor of the spectra on show (``mcaEnergyScale``): eV unless the axis is the channels."""
        return float(getattr(self,'mcaScale',1000.0) or 1000.0)

    @staticmethod
    def mcaFitAxis(energy,window,per_channel=8,least=300,most=40000):
        """Where a fit is drawn: its ``window`` cut to the spectrum's energies, at ``per_channel`` points per channel
        (at least ``least``). XeRay's window is the Range field's, 1:1000 by default: 300 points across it put one
        point every 3.3 keV, so a 0.2 keV line was drawn as a few straight strokes with its top off the fitted
        centre (owner, 2026-12-01: the fit "plotted lower in energy than the fit result would suppose")."""
        e=np.asarray(energy,float)
        e=e[np.isfinite(e)]
        if not len(e) or not all(np.isfinite(window)):
            return np.zeros(0)
        lo,hi=max(min(window),float(e.min())),min(max(window),float(e.max()))
        if not hi>lo:
            return np.zeros(0)
        channels=int(np.sum((e>=lo)&(e<=hi)))
        return np.linspace(lo,hi,int(min(max(least,per_channel*channels),most)))

    def mcaFitCurvesDrawn(self):
        """Fit lines' curves (``mcaFitCurvesOf``) as the spectra panel draws them (#475): each on the energy axis of
        the data and times its spectrum's Offset factor, as the spectrum is drawn (``mcaPlot``). A fit is left out when
        its spectrum is not on show, or its values changed since the fit (another monitor, absorber or calibration).
        The first curve of each kind carries the legend's name; all are named for Plot options' curve styles."""
        fc=getattr(self,'mcaFitCurves',None)
        if not fc:
            return []
        shown=set(getattr(self,'selectedMcaScanNums',None) or [])
        factors=getattr(self,'mcaPlotFactors',None) or {}
        out=[]
        named=set()
        for n,kind,xx,yy in fc['curves']:
            d=self.nomMcaData.get(n) if isinstance(getattr(self,'nomMcaData',None),dict) else None
            if n not in shown or d is None or not np.array_equal(np.asarray(d,float),fc['spectra'].get(n)):
                continue
            st=self.MCA_FIT_STYLE[kind]
            out.append(dict(x=np.asarray(xx,float),y=factors.get(n,1.0)*np.asarray(yy,float),colour=st['color'],
                            style=st['linestyle'],width=st['linewidth'],name=st['name'],legend=kind not in named,
                            z=2.5,key=(n,kind)))
            named.add(kind)
        return out

    def redrawMcaKeepingView(self):
        """Redraw the spectra panel's extras (the range lines, the fits, the legend) on the spectra as drawn, keeping
        the view the user is looking at (a zoom on the line stays; a change of log scale shows every point)."""
        self.mcaPlotSettings(view='keep')

    def mcaSaveImage(self,*args):
        """Save image... below the spectra (#475): the plot as the panel shows it, in a PNG, PDF or SVG drawn by
        matplotlib (views.spectra_save). With no spectra drawn, no dialog: there is nothing to save."""
        st=self.mcaSpectra.state()
        if not st['spectra']:
            self.saveNotice('Select some spectra first: none are drawn.')
            return
        name,chosen=QFileDialog.getSaveFileName(self,'Save the spectra plot',self.directory,
                                                'PNG (*.png);;PDF (*.pdf);;SVG (*.svg)')[:2]
        name=str(name)
        if not name:
            return
        if not os.path.splitext(name)[1]:       # matplotlib would add .png itself: name the file that is written
            name+=next((e for e in ('.png','.pdf','.svg') if '*'+e in str(chosen)),'.png')
        from views import spectra_save
        try:
            spectra_save.save_spectra(st,name)
        except Exception as e:
            self.notify('The image was not saved: %s' % e)
            return
        self.exportNotice([name])

    def mcaRangeKept(self):
        """The MCA Range kept between SPEC files and sessions (preference 'mca_range'; one for all files, the owner,
        2026-12-01)."""
        return str(self.prefs.get('mca_range') or prefs_store.DEFAULTS['mca_range'])

    def keepMcaRange(self):
        """Keep the MCA Range field's text when it reads min:max (two numbers); otherwise leave the kept one."""
        text=str(self.ui.mcaRanLineEdit.text()).strip()
        try:
            lo,hi=(float(t) for t in text.split(':'))
        except ValueError:
            return False
        if not (np.isfinite(lo) and np.isfinite(hi)):
            return False
        self.setPreference('mca_range',text)
        return True

    def setupMcaLayout(self):
        """The MCA tab (owner, 2026-12-01): the spectra (a pyqtgraph panel since #475, views.spectra) and the
        integrals below them in a splitter, its split kept between sessions (preference 'mca_split'); the Range field
        kept between SPEC files and sessions."""
        from PyQt5.QtWidgets import QSplitter
        from views.spectra import SpectraPanel
        u=self.ui
        lay=u.gridLayout_4
        bottom=u.mcaIntPlotMplWidget
        for w in (u.line_3,bottom):
            lay.removeWidget(w)
        u.line_3.hide()                 # the splitter's handle is the divide now
        # #475: the spectra on a pyqtgraph panel. Its plot key stays the old canvas's, so that the Plot options kept
        # before still apply to it
        top=SpectraPanel(u.mcaTab,name='mcaSpectra',plot_key='mcaPlotMplWidget')
        top.setObjectName('mcaSpectraPanel')
        top.plot_options=(lambda:self.plotOptions('mcaTab'))
        top.save_requested.connect(self.mcaSaveImage)
        u.mcaSpectraPanel=top
        self.mcaSpectra=top
        self.mcaDrawn=[]
        addendumtip.tip(u.mcaLegendCheckBox,'The legend, at the place chosen beside it.','mca.legend')
        addendumtip.tip(u.mcaLogYCheckBox,'Draws the intensity on a log scale.','mca.log-y')
        split=QSplitter(Qt.Vertical,u.mcaTab)
        split.setObjectName('mcaPlotSplitter')
        split.addWidget(top)
        split.addWidget(bottom)
        self.setupMcaSubTabs(lay,split)          # #354: the spectra are the first sub-tab
        self.keepSplitter(split,[1000,1000],'Drag to share the height between the spectra (above) and their integrals '
                          '(below); kept between sessions',key='mca_split',least=120)   # its own key, as before
        self.mcaPlotSplitter=split
        r=u.mcaRanLineEdit
        r.setText(self.mcaRangeKept())
        r.editingFinished.connect(self.keepMcaRange)
        addendumtip.tip(r,'The window, min:max in eV, for Sum All, Fit lines and the range lines on the plot.',
                        'mca.range')

    # ---- #354: the MCA tab's sub-tabs (mcacheck.LAYOUTS) ----

    MCA_CHECK_STEP_MS=250       # Fit lines' fits shown one after another in (b), as the legacy Fit All drew them
    MCA_CHECK_GAP_MS=100        # #743: the window's own time between two steps, at least, however long a step draws

    def setupMcaSubTabs(self,lay,split):
        """#354 (the owner, 2026-12-01): sub-tabs in the MCA tab. The first, "Spectra", holds the spectra and the
        integrals as before; then one per layout of ``mcacheck.LAYOUTS`` ("Fit check" first), each a figure with a row
        of controls: the spectrum shown in the single-fit panel, Play (step through every fit), and the partner line's
        half window. A layout draws only while it is shown, from ``mcaCheckState``."""
        import mcacheck
        from PyQt5.QtWidgets import QTabWidget, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSpinBox, QDoubleSpinBox
        from mplwidget import MplCanvas
        from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT
        tabs=QTabWidget(self.ui.mcaTab)
        tabs.setObjectName('mcaSubTabWidget')
        tabs.setDocumentMode(True)
        tabs.addTab(split,'Spectra')
        tabs.setTabToolTip(0,'The spectra and, below them, their integrals (Sum All, Fit lines)')
        self.mcaCheckPages=[]
        for layout in mcacheck.LAYOUTS:
            self.makeMcaCheckPage(tabs,layout)
        self.setupMcaFitSetup(tabs)        # #738: Fit setup, after Spectra (the Fit check finds its pages by widget)
        strip=getattr(self,'mcaDataStrip',None)
        if strip is not None:              # #738: the Data strip above every sub-tab
            box=QWidget(self.ui.mcaTab)
            box.setObjectName('mcaDataStripBox')
            v=QVBoxLayout(box)
            v.setContentsMargins(0,0,0,0)
            v.setSpacing(2)
            v.addWidget(strip)
            v.addWidget(tabs,1)
            lay.addWidget(box,0,0,3,1)
        else:
            box=tabs
            lay.addWidget(tabs,0,0,3,1)
        self.mcaSubTabs=tabs
        self.mcaSubTabsHost=box         # what the plots' pane of the MCA splitter holds
        self.mcaCheckPicked=0
        self.mcaCheckCache={}
        self.mcaCheckTimer=QTimer(self)
        self.mcaCheckTimer.setSingleShot(True)      # #743: each step arms the next once it is drawn (mcaCheckStep)
        self.mcaCheckTimer.setInterval(self.MCA_CHECK_STEP_MS)
        self.mcaCheckTimer.timeout.connect(self.mcaCheckTick)     # #743 step 3: mcaCheckStep, after a full draw's gap
        tabs.currentChanged.connect(lambda _i:self.mcaCheckRefresh())
        self.ui.PlotWidget.currentChanged.connect(lambda _i:self.mcaCheckRefresh())

    def makeMcaCheckPage(self,tabs,layout,pages=None,name=None,tip=None,page_tip=None,point=True,widgets=(),key=None,
                         page_key=None):
        """One sub-tab of ``layout`` (mcacheck) at the end of ``tabs``; its entry (also appended to mcaCheckPages).
        ``pages`` (#570 meta tabs): several layouts on one sub-tab, named ``name`` with tooltip ``tip``, picked in a
        page picker (tooltip ``page_tip``) that swaps the layout drawn on its canvas (``layout``: the first shown);
        ``point=False``: no spectrum spin box (pages along the scan, of no one spectrum); ``widgets``: more controls
        at the end of the control row (Compare presets' list, reference and buttons). ``key``, ``page_key``: the
        Addendum entries of the sub-tab's tooltip and of the page picker's (``layout.key`` by default for the first)."""
        import mcacheck
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QSpinBox, QDoubleSpinBox, QComboBox, QLabel
        from mplwidget import MplCanvas
        from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT
        n=len(self.mcaCheckPages)
        page=QWidget()
        page.setObjectName('mcaCheckPage%d' % n)
        v=QVBoxLayout(page)
        v.setContentsMargins(2,2,2,2)
        row=QHBoxLayout()
        picker=None
        if pages:
            picker=QComboBox(page)
            picker.setObjectName('mcaMetaPagePicker%d' % sum(1 for p in self.mcaCheckPages if p.get('pages')))
            picker.addItems([p.name for p in pages])
            for k,p in enumerate(pages):
                picker.setItemData(k,p.item_tip(),_QtNS.ToolTipRole)      # each page says what it shows, its entry follows
            if page_key:
                addendumtip.tip(picker,page_tip or '',page_key)
            else:
                picker.setToolTip(page_tip or '')
            row.addWidget(picker)
        pick=None
        if point:
            pick=QSpinBox(page)
            pick.setObjectName('mcaCheckSpectrumSpinBox' if n==0 else 'mcaCheckSpectrumSpinBox%d' % n)
            pick.setRange(1,1)
            pick.setPrefix('spectrum ')
            short=layout.pick_tip or ('The spectrum shown in the single-fit panel, counted in the order of the '
                                      'selection; clicking a point of the result panel picks it too')
            if layout.pick_key:
                addendumtip.tip(pick,short,layout.pick_key)
            else:
                pick.setToolTip(short)
        play=half=None
        if layout.controls:             # Play and the partner window belong to the Fit check only
          play=QPushButton('Play',page)
          play.setObjectName('mcaCheckPlayPushButton' if n==0 else 'mcaCheckPlayPushButton%d' % n)
          addendumtip.tip(play,'Steps through every fit in the single-fit panel, one after another.','mca.check-play')
          half=QDoubleSpinBox(page)
          half.setObjectName('mcaCheckPartnerSpinBox' if n==0 else 'mcaCheckPartnerSpinBox%d' % n)
          half.setRange(50.0,2000.0)
          half.setSingleStep(50.0)
          half.setDecimals(0)
          half.setValue(self.mcaPresetChecks()[0])     # #738: the preset's Fit check partner (300 eV by default)
          self.mcaCheckPartnerApplied=half.value()     # the preset's value the box last took (mcaCheckPartnerFromPreset)
          half.setPrefix('partner ± ')
          half.setSuffix(' eV')
          addendumtip.tip(half,'Half the window in which the partner line (Kβ or Lβ1) is fitted, for the ratio panel.',
                          'mca.check-partner')
        if pick is not None:
            row.addWidget(pick)
        if layout.controls:
            row.addWidget(play)
            row.addWidget(half)
        if layout is mcacheck.FIT_CHECK:          # #743 (e): the stopped mark, in the page's header
            live_label=QLabel(page)
            live_label.setObjectName('mcaCheckLiveLabel')
            addendumtip.tip(live_label,'Where Fit lines was stopped; what it drew is not saved.','mca.check-live')
            row.addWidget(live_label)
            self.mcaCheckLiveLabel=live_label
        for wdg in widgets:
            wdg.setParent(page)
            row.addWidget(wdg)
        row.addStretch(1)
        v.addLayout(row)
        host=QWidget(page)
        host.setObjectName('mcaCheckPlot%d' % n)
        hv=QVBoxLayout(host)
        hv.setContentsMargins(0,0,0,0)
        canvas=MplCanvas()
        canvas.figure.clear()               # the layout builds its own axes
        canvas.plot_options=(lambda:self.plotOptions('mcaTab'))
        hv.addWidget(canvas)
        hv.addWidget(NavigationToolbar2QT(canvas,host))
        panels=self.mcaCheckPanelsMake(page,host) if layout is mcacheck.FIT_CHECK else None
        if panels is not None:          # #738 Task 7b: the 1 / 2 / 4 switch, before the row's stretch
            row.insertWidget(row.count()-1,panels.switch)
        v.addWidget(host if panels is None else panels,1)
        axes=layout.build(canvas.figure)
        canvas.ax=axes.get('a') or canvas.figure.axes[0]
        entry=dict(layout=layout,page=page,canvas=canvas,axes=axes,pick=pick,play=play,half=half,dirty=True,
                   pages=list(pages) if pages else None,index=0,picker=picker,panels=panels)
        if panels is not None:
            panels.set_source(lambda e=entry:self.mcaCheckPanelsSource(e))
        self.mcaCheckPages.append(entry)
        i=tabs.addTab(page,name or layout.name)
        key=key or layout.key
        short=tip if tip is not None else layout.tip
        if key:             # a tab's tooltip: the short text and the pointer (F1 cannot reach a tab, its page carries the key)
            tabs.setTabToolTip(i,addendumtip.text(short,key))
            page.setProperty('addendum',key)
        else:
            tabs.setTabToolTip(i,short)
        if pick is not None:
            pick.valueChanged.connect(lambda v_,e=entry:self.mcaCheckPick(e,v_-1))
        if picker is not None:
            picker.currentIndexChanged.connect(lambda k,e=entry:self.mcaMetaPageChanged(e,k))
            canvas.mpl_connect('motion_notify_event',lambda ev,e=entry:self.mcaMetaHover(e,ev))
        if layout.controls:
            play.clicked.connect(lambda _c=False,e=entry:self.mcaCheckPlay(e))
            half.editingFinished.connect(lambda e=entry:self.mcaCheckChanged())
        canvas.mpl_connect('button_press_event',lambda ev,e=entry:self.mcaCheckClicked(e,ev))
        return entry

    def mcaCheckPanelsMake(self,page,host):
        """#738 Task 7b: the Fit check's 1 / 2 / 4 switch and extra panels (views.fitpreviews.McaCheckPanels), holding
        ``host`` (its canvas and toolbar); the count is a view setting, kept in the preference 'mca_check_panels'."""
        from views.fitpreviews import McaCheckPanels
        n=self.prefs.get('mca_check_panels',1)
        p=McaCheckPanels(host,page,panels=n if n in (1,2,4) else 1)
        p.panelsChanged.connect(lambda n:self.setPreference('mca_check_panels',int(n)))
        return p

    def mcaCheckPanelsSource(self,e):
        """#738 Task 7b: what the Fit check's extra panels draw: the spectra as fitted and Fit lines' stored fits of
        them (never a refit; while Fit lines runs, its fits so far, #743), the default points' series
        (mcaPreviewSeries), the selection, and why there are no fits where Fit lines' are of other spectra; None
        without spectra."""
        from lss_core import fitpreview,mcaelements_fit
        st=e.get('state')
        if not st or not st.get('spectra') or not st.get('nums'):
            return None
        nums=list(st['nums'])
        # the points' series is kept per file, scans and window (the review of 7b: not the previews' Series, which
        # reads and hashes every spectrum, on each refresh)
        o=self.mcaFitOptions
        key=(getattr(self,'specFileName',None),tuple(nums),o.x_range,mcaelements_fit.centre_of(o),
             self.ui.mcaRanLineEdit.text(),self.ui.refQcLineEdit.text())
        kept=getattr(self,'mcaCheckPanelsKept',None)
        if kept is None or kept[0]!=key:
            kept=self.mcaCheckPanelsKept=(key,self.mcaCheckPanelsSeries(nums,st['spectra']))
        s=kept[1]
        live=bool(st.get('live'))
        fits=st.get('fits') or []           # #743: while Fit lines runs, its fits so far (None: not fitted yet)
        stale=not fits and not live and getattr(self,'mcaLineFits',None) is not None
        why=fitpreview.FIT_STALE if stale else fitpreview.NO_FIT_YET if live else None
        return s,st['spectra'],fits,st.get('j'),(getattr(self,'specFileName',None),tuple(nums)),why

    def mcaCheckPanelsSeries(self,nums,spectra):
        """#738 Task 7b: a light fitpreview.Series of ``spectra`` (as fitted) for the extra panels' points and titles:
        the kind of experiment and each point's sum over the window (mcaPreviewKind), not hashed."""
        from lss_core import fitpreview
        try:
            pars=[self.mcaPar[n] for n in nums]
        except (KeyError,TypeError):
            return fitpreview.Series(spectra,data_id='-')
        kind,edge,xs,xname,window=self.mcaPreviewKind(pars)
        sof=getattr(self,'mcaScanOf',{}) or {}
        return fitpreview.Series(spectra,kind=kind,levels=fitpreview.levels_of(spectra,window),edge_index=edge,xs=xs,
                                 x_name=xname,names=[sof.get(n) for n in nums],data_id='-')

    def mcaMetaPageChanged(self,e,k):
        """The page picker of a sub-tab of several pages (#570 meta tabs) chose page ``k``: its layout is built anew on
        the sub-tab's canvas and drawn (now if on show, else when shown)."""
        if not e.get('pages') or not 0<=k<len(e['pages']):
            return
        e['index']=k
        e['layout']=e['pages'][k]
        fig=e['canvas'].figure
        fig.clear()
        e['axes']=e['layout'].build(fig)
        e['canvas'].ax=e['axes'].get('a') or fig.axes[0]
        e['state']=None
        e['dirty']=True
        if e.get('pick') is not None:       # the spin box is D1's and D7's (Compare presets)
            e['pick'].setEnabled(bool(e['layout'].pick_tip))
        self.mcaCheckRefresh()
        e['canvas'].draw_idle()

    def mcaMetaState(self):
        """The state the Element checks pages draw (views.mcameta): ``meta``, the series of the per-element result
        kept (lss_core.mcameta.element_checks) when it pairs with the rows on show (mcaElementsPaired), else None;
        ``xkey`` and ``xlabel``, the MCA tab's x axis; ``method``, the method named; ``why``, why a kept result is not
        drawn ('' when it is, or when none is kept)."""
        from lss_core import mcameta
        from views import mcameta as metaview
        xkey=('frame','q','energy')[min(max(self.ui.mcaXAxisComboBox.currentIndex(),0),2)]
        on=self.mcaElementsViewOn()
        sel=getattr(self,'mcaMetaPresetCombo',None)
        chosen=sel.currentData() if sel is not None else None
        if chosen is not None and on:       # a compared preset's per-element fits (#636 §4), display only
            cst=self.mcaCompareState()
            cd=cst.get('cmp')
            if cd is None or chosen not in cd.names:     # the shared words, with mcaCompareState's reason if any
                from views import mcacompare as cview
                return dict(meta=None,xkey=xkey,xlabel=metaview.XLABELS[xkey],method='',
                            why=cview.stale_why(cst.get('why') or ''))
            d=mcacompare.elements_data_of(cd,chosen,cd.x.get('q'),cd.x.get('energy'),    # #421: as mcaIntData's
                                          pileup=getattr(self,'mcaLinePileup',None))
            if d is None:
                return dict(meta=None,xkey=xkey,xlabel=metaview.XLABELS[xkey],method='',
                            why='preset "%s" has no per-element fit in the comparison' % chosen)
            try:
                rows=np.asarray(getattr(self,'mcaIntData',None),float)
            except (TypeError,ValueError):
                rows=None
            meta=mcameta.element_checks(d,rows)
            xkey,xlabel=metaview.x_axis(meta,xkey)
            return dict(meta=meta,xkey=xkey,xlabel=xlabel,
                        method='preset "%s" (lss_core.fitcore.presets.compare)' % chosen,why='')
        lv=self.mcaLiveShown()
        if on and lv is not None and lv.has_elements():      # #743: the elements' points so far
            d=lv.elements_data()
            rows=lv.rows() if lv.owns_pane() else getattr(self,'mcaIntData',None)
            try:
                rows=np.asarray(rows,float)
            except (TypeError,ValueError):
                rows=None
            meta=mcameta.element_checks(d,rows)
            xkey,xlabel=metaview.x_axis(meta,xkey)
            note=lv.note()
            lv.drew_full('meta',time.monotonic())   # drawn whole now: the next point waits its turn (M5)
            return dict(meta=meta,xkey=xkey,xlabel=xlabel,method=note,why='',live_note=note,elements_off=False)
        d=self.mcaElementsPaired() if on else None
        why=''
        if d is None and on and getattr(self,'mcaElementsData',None) is not None:
            why=(self.mcaElementsStale() or 'the result rows on show were made anew since (a Sum All, a merge or an '
                 'edit)')
        meta=None
        xlabel=metaview.XLABELS[xkey]
        if d is not None:
            try:
                rows=np.asarray(getattr(self,'mcaIntData',None),float)
            except (TypeError,ValueError):
                rows=None
            meta=mcameta.element_checks(d,rows)
            xkey,xlabel=metaview.x_axis(meta,xkey)     # an energy or Qz that does not vary: the frame, said
        return dict(meta=meta,xkey=xkey,xlabel=xlabel,
                    method=self.mcaElementsMethodText() if d is not None else '',why=why,
                    elements_off=self.mcaElementsTabsOn() and not on)   # shown with the fits off: says so (#738)

    def mcaMetaHover(self,e,ev):
        """The mouse over a meta page (#570): near a point of 'Elements against the sum', the fit code's words for it in a
        tooltip (views.mcameta.point_words). QToolTip, not the canvas's tooltip, which says why a kept result is not
        drawn (mcaCheckElementsTip)."""
        from views import mcameta as metaview
        from views import mcacompare as cview
        from PyQt5.QtWidgets import QToolTip
        from PyQt5.QtGui import QCursor
        text=''
        if e['layout'] is metaview.VS_SUM:
            text=metaview.point_words(e['axes'],e.get('state'),ev)
        elif any(e['layout'] is p for p in cview.HOVER):     # Compare presets: a preset's words, its bounds
            text=cview.point_words(e['axes'],e.get('state'),ev)
        if text:
            QToolTip.showText(QCursor.pos(),text,e['canvas'])
        elif e.get('hoverTip'):
            QToolTip.hideText()
        e['hoverTip']=bool(text)

    # ---- #636 §4: Compare presets (the fit code's compare, views.mcacompare.COMPARE) ----

    COMPARE_LABEL='Compare presets'        # the background task's label (runInBackground)
    COMPARE_KEY='exp.fluo.presets-compare'   # the Compare button's Addendum entry, in every state of its tooltip

    def makeMcaComparePage(self,tabs):
        """The 'Compare presets' sub-tab (#636 §4): the nine pages on one canvas with the page picker and the spin box
        (D1, D7), and in the control row the presets' list, the reference, "Compare" and "To workbook"."""
        from PyQt5.QtWidgets import QAbstractItemView,QComboBox,QListWidget
        from views import mcacompare as cview
        lst=QListWidget()
        lst.setObjectName('mcaComparePresetsListWidget')
        lst.setSelectionMode(QAbstractItemView.MultiSelection)
        lst.setFixedHeight(4*lst.fontMetrics().height()+10)        # four rows in view, a fixed size
        lst.setMinimumWidth(220)
        addendumtip.tip(lst,cview.LIST_TIP,'exp.fluo.presets-list')
        ref=QComboBox()
        ref.setObjectName('mcaCompareReferenceComboBox')
        addendumtip.tip(ref,cview.REF_TIP,'exp.fluo.presets-reference')
        btn=QPushButton('Compare')
        btn.setObjectName('mcaComparePushButton')
        btn.clicked.connect(lambda _c=False:self.mcaCompare())
        exp=QPushButton('To workbook')
        exp.setObjectName('mcaCompareExportPushButton')
        addendumtip.tip(exp,cview.EXPORT_TIP,'mca.compare-export')
        exp.clicked.connect(lambda _c=False:self.mcaCompareExport())
        ent=self.makeMcaCheckPage(tabs,cview.COMPARE[0],pages=cview.COMPARE,name=cview.NAME,tip=cview.TAB_TIP,
                                  page_tip=cview.PICK_TIP,widgets=(lst,ref,btn,exp),key=cview.TAB_KEY,
                                  page_key='exp.fluo.presets-page')
        ent.update(compare=True,list=lst,reference=ref,button=btn,export=exp)
        self.mcaComparePage=ent
        lst.itemSelectionChanged.connect(self.mcaCompareListChanged)
        ref.currentIndexChanged.connect(lambda _k:self.mcaCompareButtonState())
        self.mcaCompareFill()
        self.mcaCompareButtonState()
        return ent

    def mcaCompareChoices(self):
        """(the presets offered, the in-use one's name): lss_core.mcacompare.choices of the preset in force
        (mcaPreset) and the user's presets (the preference 'mca_presets')."""
        store={k:v for k,v in (self.prefs.get('mca_presets') or {}).items() if isinstance(v,dict)}
        return mcacompare.choices(self.mcaPreset,store)

    def mcaCompareFill(self):
        """The list made again from mcaCompareChoices, the picks kept where their names still exist (else the
        defaults: the one in use and built-ins 1, 3 and 5), then the reference. A list that already holds those
        presets (the same names and tooltips) is left as it is, its items and ticks untouched."""
        from PyQt5.QtWidgets import QListWidgetItem
        ent=getattr(self,'mcaComparePage',None)
        if ent is None:
            return
        choices,used=self.mcaCompareChoices()
        names=[c.name for c in choices]
        lst=ent['list']
        tips=[mcapresettips.item_tip(c.tip) for c in choices]     # a built-in's: the short sentence and its pointer
        if getattr(self,'mcaCompareUsed',None)==used and [(lst.item(k).text(),lst.item(k).toolTip())
                                                          for k in range(lst.count())]==[(c.name,t) for c,t in zip(choices,tips)]:
            return                              # the library as it was: nothing to make again
        kept=[n for n in (getattr(self,'mcaComparePicks',None) or []) if n in names]
        picks=kept or mcacompare.default_picks(choices,used)
        lst.blockSignals(True)
        lst.clear()
        for c,t in zip(choices,tips):
            it=QListWidgetItem(c.name)
            it.setToolTip(t)
            lst.addItem(it)
            it.setSelected(c.name in picks)
        lst.blockSignals(False)
        self.mcaComparePicks=[n for n in names if n in picks]
        self.mcaCompareUsed=used
        self.mcaCompareFillReference()

    def mcaCompareListChanged(self):
        """The ticks in the presets' list changed: the picks, the reference's choices and the button follow."""
        ent=self.mcaComparePage
        lst=ent['list']
        self.mcaComparePicks=[lst.item(k).text() for k in range(lst.count()) if lst.item(k).isSelected()]
        self.mcaCompareFillReference()
        self.mcaCompareButtonState()

    def mcaCompareFillReference(self):
        """The reference combo: the presets picked; the one shown kept, else the one in use, else the first."""
        ref=self.mcaComparePage['reference']
        now=ref.currentText()
        picks=list(getattr(self,'mcaComparePicks',None) or [])
        ref.blockSignals(True)
        ref.clear()
        ref.addItems(picks)
        want=now if now in picks else getattr(self,'mcaCompareUsed',None)
        ref.setCurrentIndex(picks.index(want) if want in picks else 0)
        ref.blockSignals(False)

    def mcaCompareReference(self):
        """The reference preset's name as the combo shows it, or None without the sub-tab."""
        ent=getattr(self,'mcaComparePage',None)
        return ent['reference'].currentText() if ent is not None else None

    def mcaCompareTarget(self):
        """(nums, plan) of the spectra compare would be given: Fit lines' spectra while its result is current
        (mcaFitsCurrent) and its rows are on show, with the per-element plan (mcaElementsPlan) and Fit lines' window
        (mcaSumScript); else (None, why not)."""
        cur=self.mcaFitsCurrent()
        if cur is None or not getattr(self,'mcaSumScript',None):
            return None,'no Fit lines of the spectra on show'
        nums=list(cur['nums'])
        if len(getattr(self,'mcaIntData',None) or [])!=len(nums):
            return None,'the result rows on show are not Fit lines\' of these spectra'
        plan=self.mcaElementsPlan(nums)
        if plan is None:
            return None,'no per-element spectra (the preference off, or a file of one element)'
        return nums,plan

    def mcaCompareButtonState(self,running=None):
        """"Compare": off, saying WAITS, without the fit code's compare; "Stop comparing" while it runs; on after a Fit
        lines whose spectra are on show with 1 to MAX_PRESETS presets ticked; else off, saying what it needs. The
        list and the reference are off while it runs; "To workbook" is on while a comparison of the spectra on show is
        kept. ``running``: None, whether the task runs (backgroundTasks); True as mcaCompare starts it, before
        runInBackground lists it."""
        from views import mcacompare as cview
        ent=getattr(self,'mcaComparePage',None)
        if ent is None:
            return
        b=ent['button']
        if running is None:
            task=(getattr(self,'backgroundTasks',None) or {}).get(self.COMPARE_LABEL)
            running=task is not None and not task.done
        ent['list'].setEnabled(not running)
        ent['reference'].setEnabled(not running)
        ent['export'].setEnabled(not running and self.mcaCompareState().get('cmp') is not None)
        if running:
            b.setText('Stop comparing')
            b.setEnabled(True)
            addendumtip.tip(b,cview.BUTTON_STOP,self.COMPARE_KEY)
            return
        b.setText('Compare')
        if not mcacompare.available():
            b.setEnabled(False)
            addendumtip.tip(b,'Off: this tab '+mcacompare.WAITS+'.'+(
                ' The module did not import: %s.' % mcacompare.import_error if mcacompare.import_error else ''),
                            self.COMPARE_KEY)
            return
        nums,why=self.mcaCompareTarget()
        if nums is None:
            b.setEnabled(False)
            addendumtip.tip(b,cview.BUTTON_NEEDS % why,self.COMPARE_KEY)
            return
        picks=getattr(self,'mcaComparePicks',None) or []
        if not 1<=len(picks)<=mcacompare.MAX_PRESETS:
            b.setEnabled(False)
            addendumtip.tip(b,cview.BUTTON_PICKS % mcacompare.MAX_PRESETS,self.COMPARE_KEY)
            return
        b.setEnabled(True)
        addendumtip.tip(b,cview.BUTTON_TIP,self.COMPARE_KEY)

    @staticmethod
    def mcaSummedRates(ents,elements):
        """D6's x: the summed rate of ``elements`` per spectrum (Mcps, dead-time factor taken out), or None when none
        is known: lss_core.mcacompare.summed_rates of point_rates, the one implementation the layout uses too."""
        return mcacompare.summed_rates(mcacompare.point_rates(ents,elements))

    def mcaCompareInputs(self,nums,eplan):
        """(lss_core.mcacompare.CompareInputs, the summed rates) for spectra ``nums`` with the per-element plan
        ``eplan``: Fit lines' plan made again (mcaLinesPlan, without the pile-up factors, which scale every preset
        alike) with Fit lines' window (mcaSumScript), the elements' series (mcaElementsSeries), dead-time factors and
        beam energies as Fit lines' per-element fits get them, the presets picked (in the list's order) and the
        reference. Raises ValueError (fitlines.Refused among them) where the spectra do not share one energy axis."""
        data=[self.mcaKeV(n) for n in nums]
        plan=self.mcaLinesPlan(nums,data)
        lo,hi=sorted(float(v) for v in self.mcaSumScript[1:3])
        plan.options=dataclasses.replace(plan.options,x_range=(lo,hi))
        ents,elements=eplan
        spectra=self.mcaElementsSeries(nums,ents,elements)
        dt=fitlines.elements_dt_factors(ents,sorted(spectra))
        choices,_used=self.mcaCompareChoices()
        by={c.name:c.preset for c in choices}
        picks=[n for n in (getattr(self,'mcaComparePicks',None) or []) if n in by]
        inp=mcacompare.inputs([by[n] for n in picks],plan,spectra,dt,
                              fitlines.elements_beams(ents,self.mcaWavelengths(nums)),self.mcaCompareReference())
        return inp,self.mcaSummedRates(ents,elements)

    def mcaCompare(self):
        """The button "Compare" (#636 §4; the owner, 2026-12-13: "compare fit models/presets on the scan, and view all
        the diagnostic plots"): the fit code's compare of the presets picked on the spectra Fit lines fitted, in a worker
        process (mcacompare.compare_job), with the soft stop: pressed again ("Stop comparing"), the presets finished
        are kept. Fit lines' results are not touched. The result is kept in memory (mcaCompareData), keyed with
        mcaElementsKeyOf, and dropped if Fit lines' rows changed meanwhile."""
        task=(getattr(self,'backgroundTasks',None) or {}).get(self.COMPARE_LABEL)
        if task is not None and not task.done:
            task.cancel()
            return
        if not mcacompare.available():
            self.notify('Compare: this tab '+mcacompare.WAITS+'.',title=self.COMPARE_LABEL,level='info')
            return
        nums,eplan=self.mcaCompareTarget()
        if nums is None:
            self.notify('Compare: Fit lines first, with the per-element fits on (%s).' % eplan,
                        title=self.COMPARE_LABEL,level='info')
            return
        picks=list(getattr(self,'mcaComparePicks',None) or [])
        offered={c.name for c in self.mcaCompareChoices()[0]}
        gone=[n for n in picks if n not in offered]
        if gone:        # a preset ticked was edited or removed meanwhile: the list made again, never fewer silently
            self.mcaCompareFill()
            self.mcaCompareButtonState()
            self.notify('Compare: no longer offered: %s (the preset in use or a saved one changed meanwhile). The '
                        'list is made again: check the ticks and press "Compare" again.'
                        % ', '.join('"%s"' % n for n in gone),title=self.COMPARE_LABEL,level='info')
            return
        if not 1<=len(picks)<=mcacompare.MAX_PRESETS:
            self.notify('Compare: tick 1 to %d presets in the list.' % mcacompare.MAX_PRESETS,
                        title=self.COMPARE_LABEL,level='info')
            return
        try:
            inp,rates=self.mcaCompareInputs(nums,eplan)
        except (ValueError,IndexError) as e:
            self.notify('Compare: the spectra cannot be compared as one series (%s).' % e,title=self.COMPARE_LABEL)
            return
        rows=self.mcaIntData
        key=self.mcaElementsKeyOf(nums)
        self.mcaCompareButtonState(running=True)     # "Stop comparing" while it runs
        t0=time.monotonic()
        try:
            cmp=self.runInBackground(self.COMPARE_LABEL,mcacompare.compare_job,inp,process=True,
                                     soft_stop_s=procjob.SOFT_STOP_S,keep_task=True)
        except procjob.StopTimedOut:
            self.notify('Compare: the fit code\'s compare did not come back within %g s of Stop; nothing is kept. Fit '
                        'lines\' results are as they were.' % procjob.SOFT_STOP_S,title=self.COMPARE_LABEL,
                        level='info')
            return
        except progressmod.Cancelled:
            if not getattr(self,'mcaCompareClosing',False):
                self.notify('Compare: stopped before any preset was kept; Fit lines\' results are as they were.',
                            title=self.COMPARE_LABEL,level='info')
            return
        except (procjob.JobFailed,ImportError,np.linalg.LinAlgError,ValueError,RuntimeError,FloatingPointError,
                TypeError,AttributeError,KeyError) as e:        # the last three: compare's interface not as expected
            self.log.exception('Compare failed')
            self.notify('Compare: the fit code\'s compare failed (%s); Fit lines\' results are as they were.' % e,
                        title=self.COMPARE_LABEL)
            return
        finally:
            task=(getattr(self,'endedTasks',None) or {}).pop(self.COMPARE_LABEL,None)
            self.mcaCompareButtonState()
        if cmp is statusprogress.BUSY:
            return
        # Stop was pressed and the result came back (a process's ``stopped``; a thread shares its Progress)
        stopped=bool(getattr(task,'stopped',False) or getattr(getattr(task,'progress',None),'cancelled',False))
        seconds=time.monotonic()-t0
        if not self.prefs.get('mca_elements',False):      # turned off meanwhile: nothing is kept with it off
            self.notify('Compare: the per-element fits were turned off while the presets were compared; the '
                        'comparison is dropped.',title=self.COMPARE_LABEL,level='info')
            return
        if self.mcaIntData is not rows or self.mcaElementsKeyOf(nums)!=key:
            self.notify('Compare: the result rows or the spectra changed while the presets were compared (a sum, a '
                        'merge or another selection); the comparison is dropped. Press "Compare" again to make it.',
                        title=self.COMPARE_LABEL,level='info')
            return
        r=np.asarray(rows,float)
        try:
            cd=mcacompare.build(cmp,inp,r[:,0],dict(frame=r[:,0],q=r[:,1],energy=r[:,2]),rates=rates,
                                seconds=seconds,stopped=stopped,
                                line_p=getattr(mcacompare.compare_function(),'LINE_P',None))
        except (ValueError,TypeError,AttributeError,KeyError) as e:
            self.log.exception('Compare: the result was not read')
            self.notify('Compare: the fit code\'s result is not of these spectra (%s); dropped.' % e,
                        title=self.COMPARE_LABEL)
            return
        cd.key=key
        self.mcaCompareData=cd
        self.mcaCompareFillSelector()
        self.notify(mcacompare.done_text(cd),title=self.COMPARE_LABEL,level='info')
        self.mcaCompareButtonState()
        self.mcaCheckChanged()

    def mcaCompareState(self):
        """The state the Compare presets pages draw (views.mcacompare): ``cmp``, the kept CompareData while it is of
        the spectra on show (mcaElementsStale with it, and Fit lines' rows the same frames), else None; ``why`` and
        ``why_tip``, why a kept one is not drawn; ``waits``, compare not there; ``spectra``, the points for the spin
        box; ``xkey``, ``xlabel``."""
        from views import mcameta as metaview
        xkey=('frame','q','energy')[min(max(self.ui.mcaXAxisComboBox.currentIndex(),0),2)]
        waits=not mcacompare.available()
        cd=getattr(self,'mcaCompareData',None)
        why=''
        if cd is not None and not waits:
            why=self.mcaElementsStale(kept=cd) or ''
            rows=getattr(self,'mcaIntData',None) or []
            if not why:
                try:
                    same=len(rows)==cd.P and np.allclose([float(r[0]) for r in rows],cd.frame)
                except (TypeError,ValueError,IndexError):
                    same=False
                if not same:
                    why='the result rows on show were made anew since (a Sum All, a merge or an edit)'
        drawn=cd if (cd is not None and not waits and not why) else None
        xlabel=metaview.XLABELS[xkey]
        if drawn is not None:
            xkey,xlabel=metaview.x_axis(dict(x=drawn.x),xkey)
        nums,_why=self.mcaCompareTarget()
        n=drawn.P if drawn is not None else len(nums or [])
        from views import mcacompare as cview
        return dict(cmp=drawn,waits=waits,why=why,why_tip=cview.stale_tip(why) if why else '',
                    spectra=list(range(n)),xkey=xkey,xlabel=xlabel)

    def mcaCompareExport(self):
        """"To workbook": D9's table as one saved result (lss_core.mcacompare.workbook_item, kind 'preset compare');
        the ids saved."""
        cd=self.mcaCompareState().get('cmp')
        if cd is None:
            self.notify('Compare: nothing to save: press "Compare" for the spectra on show first.',
                        title=self.COMPARE_LABEL,level='info')
            return []
        return self.saveToWorkbook(mcacompare.KIND,[mcacompare.workbook_item(cd,self.selectedScanNums)])

    def mcaCompareFillSelector(self):
        """Element checks' preset selector (#636 §4): "Fit lines' fits", then each preset compared on the spectra on
        show that has a per-element fit; the one chosen kept where it is still offered."""
        from views import mcacompare as cview
        sel=getattr(self,'mcaMetaPresetCombo',None)
        if sel is None:
            return
        cd=self.mcaCompareState().get('cmp')
        names=[n for n in (cd.drawn() if cd is not None else []) if getattr(cd.row(n),'fit',None) is not None]
        now=sel.currentData()
        sel.blockSignals(True)
        sel.clear()
        sel.addItem(cview.SELECTOR_FIT_LINES,None)
        for n in names:
            sel.addItem(n,n)
        sel.setCurrentIndex(1+names.index(now) if now in names else 0)
        sel.blockSignals(False)

    def mcaCheckShown(self):
        """The layout entry on show (the MCA tab and that sub-tab current), else None."""
        tabs=getattr(self,'mcaSubTabs',None)
        if tabs is None or self.ui.PlotWidget.currentWidget() is not self.ui.mcaTab:
            return None
        # by the page on show, not by its position: a sub-tab put before a layout's (#738's Fit setup, after
        # Spectra) would shift every position
        shown=tabs.currentWidget()
        return next((e for e in getattr(self,'mcaCheckPages',[]) if e['page'] is shown),None)

    def mcaCheckChanged(self,play=False):
        """The spectra, the fits or a setting changed: every layout is to be redrawn; the one on show now. ``play``
        (after Fit lines): step through the fits in the single-fit panel."""
        for e in getattr(self,'mcaCheckPages',[]):
            e['dirty']=True
        self.mcaCheckTimer.stop() if getattr(self,'mcaCheckTimer',None) is not None else None
        # #743 ruling 2: the results changed (a row deleted, a merge, a sum), so a play that waits for the elements'
        # stage is not owed, as a change stopped a running play before; the stage's own landing keeps it
        self.mcaCheckPlayHeld=None
        e=self.mcaCheckShown()
        if e is None:
            return
        if play:
            self.mcaCheckPicked=0
        self.mcaCheckRefresh()
        if play:
            self.mcaCheckPlay(e)

    @heartbeat.timed('Fit check: refresh')
    def mcaCheckRefresh(self,panels=True):
        """Redraw the layout on show if it is to be redrawn (``dirty``). ``panels`` False (#743, the partner areas
        arrived): the Fit check's extra panels are left as they are; they draw no partner. Nothing while held
        (mcaCheckHolding, #743 step 3: the page stays marked, and is redrawn once, later)."""
        self.mcaLivePaneCatchUp()          # #743 (b): the result pane caught up on its show; the header's mark current
        if getattr(self,'mcaCheckHeld',0):
            return
        e=self.mcaCheckShown()
        if e is not None and e.get('compare') and not (getattr(self,'backgroundTasks',None) or {}).get(
                self.COMPARE_LABEL):
            self.mcaCompareFill()               # on show: the presets as the library holds them now
            self.mcaCompareButtonState()
        if e is None or not e['dirty']:
            return
        # #743: the partner areas are only asked for here (a worker computes them; mcaPartnerPoll draws them)
        with heartbeat.section('Fit check: state built (mcaCheckState; the partner areas asked for)'):
            st=self.mcaCheckState(e)
        import mcacheck
        if st is None and e['layout'] is mcacheck.ELEMENTS and self.mcaElementsTabsOn() and not self.mcaElementsViewOn():
            st=dict(elements_off=True)  # no spectra on show (the list rebuilt as the switch went off): still says so (#738)
        if e['pick'] is not None:
            n=len(st.get('spectra') or []) if st else 0
            e['pick'].blockSignals(True)
            e['pick'].setRange(1,max(n,1))
            if n:                   # #570: a page with nothing to pick (no comparison yet) keeps the shared pick
                self.mcaCheckPicked=min(self.mcaCheckPicked,n-1)
            e['pick'].setValue(min(self.mcaCheckPicked+1,max(n,1)))
            e['pick'].blockSignals(False)
        if st:
            st['picked']=self.mcaCheckPicked
        e['state']=st
        with heartbeat.section('Fit check: layout drawn (artists, before the canvas draw)'):
            e['layout'].draw(e['axes'],st)
        self.mcaCheckElementsTip(e)
        e['dirty']=False
        e['canvas'].draw_idle()
        if panels and e.get('panels') is not None:     # #738 Task 7b: the extra panels, where 2 or 4 are shown
            with heartbeat.section('Fit check: extra panels refreshed'):
                e['panels'].refresh()

    def mcaCheckElementsTip(self,e):
        """The Elements page, or (b) showing an element, says in its tooltip why the kept per-element fits are not
        drawn (mcaElementsStale); the tooltip is touched only then, and cleared once they are drawn again."""
        import mcacheck
        st=e.get('state')
        why=''
        if e.get('pages'):
            why=(st or {}).get('why') or ''        # the meta pages: their state says why (mcaMetaState)
        elif st and st.get('elements_stale') and (e['layout'] is mcacheck.ELEMENTS or st.get('b_element')):
            why=st['elements_stale'](int(st.get('picked',0)))
        if why:
            e['canvas'].setToolTip((st or {}).get('why_tip') or self.mcaElementsStaleTip(why))
            e['elementsTip']=True
        elif e.get('elementsTip'):
            e['canvas'].setToolTip('')
            e['elementsTip']=False

    @heartbeat.timed('Fit check: a spectrum picked')
    def mcaCheckPick(self,e,i,stop=True,now=False,also=()):
        """Show spectrum ``i`` (from 0) in the single-fit panel. ``now`` (a step of Play or a live fit, #743): drawn
        before this returns, and only the single-fit panel where the layout can (its ``part_axes``; the canvas's
        draw_part blits them over the rest of the last full picture): a full draw of the Fit check took ~0.35 s,
        longer than a step, and the window had no time between steps. ``also``: more panels drawn with (b) and blitted
        with it (#743: Fit lines' live (c))."""
        if stop:
            self.mcaCheckTimer.stop()
            self.mcaCheckStops=getattr(self,'mcaCheckStops',0)+1    # #743 step 3: a play asked for before is not started
        if e.get('pick') is None:               # a sub-tab of no one spectrum (the meta pages): nothing to pick here
            return
        self.mcaCheckPicked=int(i)
        self.mcaCheckElement=None               # a spectrum picked shows the sum's own fit in (b)
        for p in self.mcaCheckPages:
            if p is not e:
                p['dirty']=True                 # the other pages show the spectrum picked here
        if e['pick'].value()!=self.mcaCheckPicked+1:      # the spin box shows what is picked, however it was picked
            e['pick'].blockSignals(True)
            e['pick'].setValue(self.mcaCheckPicked+1)
            e['pick'].blockSignals(False)
        st=e.get('state')
        if not st or e['dirty']:
            self.mcaCheckRefresh()
            return
        st['picked']=self.mcaCheckPicked
        if not st.get('live_b'):        # #743 ruling 2: while the elements come (b) keeps showing an element
            st['b_element']=None
        names=tuple(getattr(e['layout'],'part_axes',()))+tuple(also)
        part=[e['axes'][n] for n in names if n in e['axes']] if now else []
        if part:
            e['canvas'].note_part(part)         # the area the panel covers now, to be painted over
        with heartbeat.section('Fit check: layout drew panel (b) (artists, before the canvas draw)'):
            e['layout'].draw(e['axes'],st,part='b')
            for name in also:
                e['layout'].draw(e['axes'],st,part=name)
        self.mcaCheckElementsTip(e)
        if part:
            e['canvas'].draw_part(part)
        else:
            e['canvas'].draw_idle()

    def mcaCheckPlay(self,e):
        """Step through every fit, from the first, one each MCA_CHECK_STEP_MS, and never closer than MCA_CHECK_GAP_MS
        after the step before has been drawn (mcaCheckStep)."""
        st=e.get('state')
        if not st or not st.get('fits'):
            return
        self.mcaCheckPlaying=e
        e['pick'].blockSignals(True)
        e['pick'].setValue(1)
        e['pick'].blockSignals(False)
        self.mcaCheckPick(e,0,stop=False)
        if len(st['fits'])>1:
            self.mcaCheckTimer.start(self.MCA_CHECK_STEP_MS)

    def mcaCheckTick(self):
        """The play timer's tick: the next step (mcaCheckStep), unless a full draw of the page on show ended less than
        MCA_CHECK_GAP_MS ago (#743 step 3: the page drawn whole with Fit lines' result in the pass before the play's first
        step, or after the partner's arrival); then the step comes MCA_CHECK_GAP_MS after that draw, as after a step's
        own drawing, so that the window has its time between the two. A tick that fires a few ms early (Qt's coarse
        timers may, by up to 5 %) is taken as on time: within 10 ms of the gap's end the step is made."""
        e=getattr(self,'mcaCheckPlaying',None)
        cv=e.get('canvas') if e else None
        since=time.monotonic()-getattr(cv,'_lss_drawn_at',float('-inf'))
        if 0<=since<self.MCA_CHECK_GAP_MS/1000.0-0.01:
            self.mcaCheckTimer.start(max(1,int(round(self.MCA_CHECK_GAP_MS-1000.0*since))))
            return
        self.mcaCheckStep()

    @heartbeat.timed('Fit check: play step')     # the play timer's tick (timeout passes no argument)
    def mcaCheckStep(self):
        """One step of Play. #743: drawn before the next is armed (the timer is single-shot), and the next comes
        MCA_CHECK_STEP_MS after this one began, or MCA_CHECK_GAP_MS after it was drawn if that is later, so that a
        slow drawing slows the play and leaves the window its time, where a repeating timer fired again as soon as
        each ~0.35 s draw ended (a frozen window during and after Fit lines)."""
        began=time.monotonic()
        e=getattr(self,'mcaCheckPlaying',None)
        st=e.get('state') if e else None
        if not st or self.mcaCheckShown() is not e or self.mcaCheckPicked+1>=len(st.get('fits') or []):
            self.mcaCheckTimer.stop()
            return
        e['pick'].blockSignals(True)
        e['pick'].setValue(self.mcaCheckPicked+2)
        e['pick'].blockSignals(False)
        self.mcaCheckPick(e,self.mcaCheckPicked+1,stop=False,now=True)
        cv=e['canvas']
        if getattr(cv,'_draw_pending',False):   # the page was redrawn whole (new results): drawn now, not after
            cv.draw()
            cv.update()
        if self.mcaCheckPicked+1>=len(st['fits']):
            self.mcaCheckTimer.stop()
            return
        spent=int(1000*(time.monotonic()-began))
        self.mcaCheckTimer.start(max(self.MCA_CHECK_GAP_MS,self.MCA_CHECK_STEP_MS-spent))

    def mcaCheckClicked(self,e,ev):
        """A click on a point of the result panel picks its spectrum; on the Elements page, on a panel opens it in (b)."""
        import mcacheck
        if e.get('pages'):                      # the meta pages: a click does nothing
            return
        tb=getattr(e['canvas'],'toolbar',None)  # #741: a press that starts a zoom box or a pan is the toolbar's, not a
        if tb is not None and str(getattr(tb,'mode','') or ''):     # pick (it switched sub-tab before the zoom)
            return
        if e['layout'] is mcacheck.ELEMENTS:
            self.mcaElementsPanelClicked(e,ev)
            return
        st=e.get('state')
        if not st or ev.inaxes is not e['axes'].get('c') or ev.xdata is None or st.get('rows') is None:
            return
        x=np.asarray(st['rows']['x'],float)
        if not len(x):
            return
        y=np.asarray(st['rows']['y'],float)
        ax=e['axes']['c']
        pts=ax.transData.transform(np.column_stack([x,np.where(np.isfinite(y),y,0.0)]))
        i=int(np.argmin(np.hypot(pts[:,0]-ev.x,pts[:,1]-ev.y)))
        e['pick'].blockSignals(True)
        e['pick'].setValue(i+1)
        e['pick'].blockSignals(False)
        self.mcaCheckPick(e,i)

    def mcaShowFitCheck(self,later=False):
        """The Fit check sub-tab brought forward (owner, 2026-12-08: "Bring the Fit check pane forward when fitting
        starts"); its entry, or None without the sub-tabs. ``later`` (Fit lines, #743 step 3): a new run takes the Fit
        check over, so the last run's redraw still to come is dropped (its play never started), and the page comes
        forward and is redrawn in a later pass of the event loop (mcaCheckLater), where the live start's redraw
        replaces it; before, it was drawn with the last run's fits and drawn again at once for the live start."""
        tabs=getattr(self,'mcaSubTabs',None)
        pages=getattr(self,'mcaCheckPages',None) or []
        if tabs is None or not pages:
            return None
        shown=tabs.currentWidget() is pages[0]['page']       # by its page: Fit setup comes before it (#738)
        if later:
            self.mcaCheckLaterDrop()
            self.mcaCheckForward=not shown
            self.mcaCheckLater(self.mcaCheckForwardRefresh)
        elif not shown:
            tabs.setCurrentWidget(pages[0]['page'])
        return pages[0]

    def mcaCheckForwardNow(self):
        """Bring the Fit check forward now, without redrawing it, if Fit lines asked for it later (#743 step 3,
        mcaShowFitCheck(later=True)): the page comes forward in the pass that redraws it, so that the draw its resize
        asks for and the redraw's are one, of the new state. True when it came forward now."""
        if not getattr(self,'mcaCheckForward',False):
            return False
        self.mcaCheckForward=False
        tabs=getattr(self,'mcaSubTabs',None)
        pages=getattr(self,'mcaCheckPages',None) or []
        if tabs is None or not pages or tabs.currentWidget() is pages[0]['page']:
            return False
        with self.mcaCheckHolding():
            tabs.setCurrentWidget(pages[0]['page'])
        return True

    def mcaCheckForwardRefresh(self):
        """The Fit check brought forward if Fit lines asked for it (mcaCheckForwardNow), then the page on show redrawn
        if it is to be (mcaCheckRefresh)."""
        self.mcaCheckForwardNow()
        self.mcaCheckRefresh()

    @contextlib.contextmanager
    def mcaCheckHolding(self):
        """``with self.mcaCheckHolding():`` mcaCheckRefresh draws nothing (#743 step 3): the pages stay marked to be
        redrawn, and the caller has them redrawn once, after (mcaCheckChanged, mcaCheckChangedLater). Fit lines' result
        reaches the result list, the spectra and the Fit check's own call, and each redrew the Fit check's state and
        layout."""
        self.mcaCheckHeld=getattr(self,'mcaCheckHeld',0)+1
        try:
            yield
        finally:
            self.mcaCheckHeld-=1

    # #743 step 3: the Fit check's redraws at Fit lines' start and at the end of its sum stage are each made in a pass
    # of the event loop of their own, after the rest of the turn that asks for them (the monitor rule and the plan;
    # the result applied to the rows, lists and spectra), and its draw in the pass after that. The canvas's pixels
    # changed only at its draw before too, which draw_idle left to the next pass; they now change two passes later
    # (tens of ms), and the Fit check comes forward at Fit lines' start with its first redraw, as late. Meanwhile the
    # page shows the picture it had (the last run's at the start, the live fits at the end of the sum), never one half
    # redrawn. Each redraw is dropped (never made) when a newer one replaces it (mcaCheckLaterDrop: the live start, the
    # live display's end, the window's close), and checks that the results it was asked for are still on show.

    def mcaCheckLater(self,fn):
        """Call ``fn()`` two passes of the window's event loop after the one running now (a zero-time single shot
        posted, which posts another), so that the window can handle its own events (input, paints, timers) between
        this turn's work and ``fn``'s. Kept in ``mcaCheckLaterCalls`` until it runs; dropped by mcaCheckLaterDrop; made
        at once by mcaCheckSettle."""
        call=dict(gen=getattr(self,'mcaCheckLaterGen',0),fn=fn)
        self.__dict__.setdefault('mcaCheckLaterCalls',[]).append(call)
        QTimer.singleShot(0,lambda:QTimer.singleShot(0,lambda:self.mcaCheckLaterRun(call)))
        return call

    def mcaCheckLaterRun(self,call):
        """Make ``call`` (mcaCheckLater's) if it is still to be made: not run yet, not dropped since, the window not
        deleted."""
        from PyQt5 import sip
        if sip.isdeleted(self):
            return
        calls=getattr(self,'mcaCheckLaterCalls',None) or []
        if not any(c is call for c in calls):
            return
        calls[:]=[c for c in calls if c is not call]
        if call['gen']==getattr(self,'mcaCheckLaterGen',0):
            call['fn']()

    def mcaCheckLaterDrop(self):
        """Drop every redraw mcaCheckLater still holds: none of them is made."""
        self.mcaCheckLaterGen=getattr(self,'mcaCheckLaterGen',0)+1
        self.mcaCheckLaterCalls=[]

    def mcaCheckSettle(self):
        """Make now, in order, every redraw mcaCheckLater still holds: for callers that read the settled Fit check at
        once (tests, mcaPartnerWait). True when there was one."""
        calls=list(getattr(self,'mcaCheckLaterCalls',None) or [])
        for call in calls:
            self.mcaCheckLaterRun(call)
        return bool(calls)

    def mcaCheckChangedLater(self,play=False,current=None):
        """mcaCheckChanged in two turns (#743 step 3): every layout marked to be redrawn and the play stopped now, so
        that anything drawn meanwhile draws the new results; the layout on show redrawn (and ``play``ed) in a later pass
        (mcaCheckLater), unless Fit lines is running again or ``current()`` says the results it was asked for are no
        longer the ones on show (whatever replaced them redrew the Fit check). The play is not started where a spectrum
        was picked by hand meanwhile (mcaCheckPick with ``stop``, which stops a play already started)."""
        for e in getattr(self,'mcaCheckPages',[]):
            e['dirty']=True
        if getattr(self,'mcaCheckTimer',None) is not None:
            self.mcaCheckTimer.stop()
        stops=getattr(self,'mcaCheckStops',0)

        def redraw():
            forward=self.mcaCheckForwardNow()
            if getattr(self,'mcaLive',None) or (current is not None and not current()):
                if forward:             # brought forward now: drawn as it is
                    self.mcaCheckRefresh()
                return
            e=self.mcaCheckShown()
            if e is None:
                return
            # #743: the Elements page is not played while live: the elements' stage follows and fills it in
            # (mcaLiveFull). Ruling 2 (main man's reading of the owner's m743c, 2026-12-20): nor the Fit check, whose
            # (b) shows the newest element meanwhile; its play of the landed sum waits for the stage's end
            # (mcaCheckPlayRelease)
            import mcacheck
            lr=self.mcaLiveRunning()
            live_page=lr is not None and (e['layout'] is mcacheck.ELEMENTS or (
                e['layout'] is mcacheck.FIT_CHECK and lr.stage=='elements' and self.mcaElementsViewOn()))
            playing=play and getattr(self,'mcaCheckStops',0)==stops and not live_page
            if play and live_page and e['layout'] is mcacheck.FIT_CHECK and getattr(self,'mcaCheckStops',0)==stops:
                self.mcaCheckPlayHeld=stops
            if playing:
                self.mcaCheckPicked=0
            self.mcaCheckRefresh()
            if playing:
                self.mcaCheckPlay(e)
        return self.mcaCheckLater(redraw)

    def mcaLiveStart(self,nums,elements=(),recommended=False):
        """Fit lines starts: its live display (#743, views.mcalive.LiveState, ``mcaLiveShow``) fills in point by
        point, apart from the results. Panel (b) shows each spectrum's fit as it comes in (mcaLiveFits): XeRay's
        first, then the reader's in its place. The last run's fits, results and ratios are not shown meanwhile, as
        they are about to be replaced. ``mcaLive`` is the sum stage's run flag, as before. The page is redrawn in a
        later pass of the event loop (#743 step 3, mcaCheckLater). ``elements``: the detector elements whose fits may
        come. ``recommended``: the method is chosen from the conditions (#743 (d)): each method tried is drawn as it
        comes, the Fit check's header saying the method is chosen at the end."""
        from views import mcalive
        pars=[self.mcaPar.get(n,{}) for n in nums]
        show=self.mcaLiveShow=mcalive.LiveState(nums,elements,axes=mcalive.axes_of(nums,pars),
                                                rows_then=getattr(self,'mcaIntData',None),recommended=recommended)
        self.mcaLive=True                   # the run flag alone; the fits are the live display's (the review's M1)
        self.mcaCheckPlayHeld=None          # ruling 2: a play that waited for the last run's elements is not owed
        self.mcaLiveLabelRefresh()
        self.mcaPartnerDrop()               # #743: the last run's partner areas, if still computing, are not used
        self.mcaPartnerHeld=None
        for e in getattr(self,'mcaCheckPages',[]):
            e['dirty']=True
        if getattr(self,'mcaCheckTimer',None) is not None:
            self.mcaCheckTimer.stop()
        self.mcaCheckPicked=0
        # #743 step 3: redrawn in a pass of its own, after the rest of Fit lines' first turn; it replaces any redraw
        # still to come (the page brought forward, the last run's), and is dropped if this run ends first
        self.mcaCheckLaterDrop()
        self.mcaCheckLater(lambda:self.mcaCheckForwardRefresh()
                           if getattr(self,'mcaLive',None) and getattr(self,'mcaLiveShow',None) is show else None)

    @heartbeat.timed('Fit lines: live fits (each as it comes)')
    def mcaLiveFits(self,items):
        """``items``: what Fit lines' jobs emit (lss_core.procjob, live): ('xeray', k, fit), then ('fit', k, fit) (the
        reader's, which replaces XeRay's) and ('point', k, fitlines.LivePoint) (#743: the point's rows and the
        elements' fits), also through the one entry (#739 step 9). They go into the live display; only the display on
        show is drawn (mcaLiveDraw), and the others are marked and caught up when shown. Nothing after Stop. With the
        recommended fit, ('method', i, words) starts the next method tried (#743 (d)): what the last one drew is
        dropped and the display on show is drawn whole (mcaLiveNewTry)."""
        show=self.mcaLiveRunning()
        if show is None:
            return
        fits,points=show.take(items)
        if show.cleared:
            show.cleared=False
            self.mcaLiveNewTry(show)
        elif fits or points:
            self.mcaLiveDraw(show,fits,points)

    def mcaLiveNewTry(self,show):
        """#743 (d): the recommender started its next method: every display is marked, the Fit check's header says the
        method tried, and the display on show is drawn whole from the new try's fits so far (the last try's are gone)."""
        for e in getattr(self,'mcaCheckPages',[]):
            if self.mcaLiveKind(e) in ('check','elements'):
                e['dirty']=True
        show.dirty['pane']=True
        self.mcaLiveLabelRefresh()
        if self.mcaLiveOnShow()=='pane':
            self.mcaLivePaneDraw(show,full=True)
        else:
            self.mcaCheckForwardNow()       # a try came before the live start's redraw: on show now
            self.mcaCheckRefresh()

    def mcaLiveEnd(self,redraw=False):
        """Fit lines' sum stage ended. ``redraw``: it gave no result. If Stop came (mcaLiveStopped marked the live
        display, #743 (e)), what was drawn stays, marked, and the Fit check shows it. If it failed (no mark), the
        live drawing is dropped and the Fit check shows the last run's fits again. After a result, mcaFitLines
        lands it (mcaLiveLandSum) and redraws the Fit check with it."""
        if getattr(self,'mcaLive',None) is None:
            return
        self.mcaLive=None
        self.mcaPartnerDrop()               # #743: nothing asked before the run ended is used after it
        self.mcaCheckLaterDrop()            # #743 step 3: nor the live start's redraw, if it is still to come
        if redraw:
            show=getattr(self,'mcaLiveShow',None)
            if show is not None and show.stopped is None:
                self.mcaLiveClear(redraw=True,pages=False)     # failed: the result pane as it was
            self.mcaCheckForwardNow()       # brought forward, if that was still to come, and drawn as it was
            self.mcaCheckChanged()
        else:
            for e in getattr(self,'mcaCheckPages',[]):
                e['dirty']=True
            if getattr(self,'mcaCheckForward',False):           # still to come: brought forward with the result
                self.mcaCheckLater(self.mcaCheckForwardRefresh)

    def mcaLiveShown(self):
        """#743: the live display (views.mcalive.LiveState) while it is the one to draw, else None. It is the one to
        draw while it runs in the sum's stage, whatever the last run's rows do meanwhile (the final review's M2: a
        row deleted mid-run hid it, and the Fit check froze on "fitting..."). Stopped, or in the elements' stage, it
        is the one to draw while the result rows on show are those it stopped over or landed (``rows_then``), and,
        once stopped, while its spectra are all selected. It only says so (the final review's M3): the selection
        handler drops a stopped one whose spectra left the selection (mcaLiveDropLeft); the next Fit lines and a
        file opened drop it outright (mcaLiveClear)."""
        show=getattr(self,'mcaLiveShow',None)
        if show is None:
            return None
        if (show.stopped is not None or show.stage!='sum') and getattr(self,'mcaIntData',None) is not show.rows_then:
            return None
        if show.stopped is not None and not set(show.nums)<=set(getattr(self,'selectedMcaScanNums',None) or []):
            return None
        return show

    def mcaLiveDropLeft(self):
        """#743 (e), from the selection handler: a stopped display whose spectra left the selection is dropped for
        good, and the result pane redrawn from the results where it was on show."""
        show=getattr(self,'mcaLiveShow',None)
        if show is None or show.stopped is None or \
                set(show.nums)<=set(getattr(self,'selectedMcaScanNums',None) or []):
            return
        self.mcaLiveClear(redraw=getattr(self,'mcaIntData',None) is show.rows_then,pages=False)

    def mcaLiveRunning(self):
        """The live display while its run goes on (not stopped), else None."""
        show=self.mcaLiveShown()
        return show if show is not None and show.stopped is None else None

    def mcaLiveOnShow(self):
        """#743: which live display is on show: 'pane' (the Spectra sub-tab: the result pane under the spectra),
        'check' (the Fit check), 'elements' (the Elements sub-tab), 'meta' (Element checks), or None (another tab or
        sub-tab)."""
        import mcacheck
        tabs=getattr(self,'mcaSubTabs',None)
        if tabs is None or self.ui.PlotWidget.currentWidget() is not self.ui.mcaTab:
            return None
        if tabs.currentWidget() is getattr(self,'mcaPlotSplitter',None):
            return 'pane'
        e=self.mcaCheckShown()
        if e is None:
            return None
        if e is getattr(self,'mcaMetaPage',None):
            return 'meta'
        if e['layout'] is mcacheck.FIT_CHECK:
            return 'check'
        if e['layout'] is mcacheck.ELEMENTS:
            return 'elements'
        return None

    def mcaLiveDraw(self,show,fits,points):
        """#743 (a), (b): after a batch of the jobs' items, only the display on show is drawn; the others are marked
        and drawn when shown (mcaCheckRefresh, mcaLivePaneCatchUp). What is drawn and marked is
        views.mcalive.route's decision; here are only the widgets, the timer and the canvases. The Elements page and
        Element checks are drawn whole only for a batch with an element point, and at most once a second
        (mcaLiveFull)."""
        from views import mcalive
        if show.stage=='sum':
            self.mcaCheckForwardNow()       # #743 step 3: a fit came before the live start's redraw: on show now
        pts=list(points)
        sums=bool(pts) and bool(show.got_sum[pts].any())
        el=bool(pts) and bool(show.got_el[pts].any())
        where=self.mcaLiveOnShow()
        wait=self.mcaLiveWait(show,where) if where in ('elements','meta') and el else 0.0
        dirty,draw=mcalive.route(show.stage,where,bool(fits),sums,el,wait)
        for p in getattr(self,'mcaCheckPages',[]):
            if self.mcaLiveKind(p) in dirty:
                p['dirty']=True
        if 'pane' in dirty:
            show.dirty['pane']=True
        if draw=='pane':
            self.mcaLivePaneDraw(show)
        elif draw=='check':
            self.mcaLiveCheckDraw(show,fits,points)
        elif draw in ('full','later'):
            self.mcaLiveFull(show,where,wait)

    def mcaLiveKind(self,e):
        """#743: which live display page entry ``e`` is, in views.mcalive.route's words: 'check' (the Fit check),
        'elements' (the Elements page), 'meta' (Element checks), or None (another page: the live display draws nothing
        there)."""
        import mcacheck
        if e is getattr(self,'mcaMetaPage',None):
            return 'meta'
        if e.get('pages') or e.get('compare'):
            return None
        if e['layout'] is mcacheck.FIT_CHECK:
            return 'check'
        if e['layout'] is mcacheck.ELEMENTS:
            return 'elements'
        return None

    def mcaLiveCheckDraw(self,show,fits,points):
        """#743: the Fit check on show during Fit lines' sum: the newest fit in (b), its spectrum picked, and its
        result so far in (c), both blitted (#743 step 2, as a step of Play). The extra panels of 1 / 2 / 4 draw the
        fits that came at their points. It serves the Fit check alone (views.mcalive.route): the Elements page has no
        part to blit, so a pick there is a whole draw (the final review's I1)."""
        import mcacheck
        e=self.mcaCheckShown()
        if show.stage=='elements':
            self.mcaLiveCheckElementDraw(show,e)
            return
        if show.last is None or e is None or e.get('pick') is None or e['layout'] is not mcacheck.FIT_CHECK:
            return
        if not (e.get('state') or {}).get('live'):
            e['dirty']=True                 # shown since the start: built from the live fits now
        whole=e['dirty'] or not e.get('state')
        also=()
        if points and not whole and e['layout'] is mcacheck.FIT_CHECK:
            with heartbeat.section('Fit lines: live, Fit check (c) rows'):
                self.mcaLiveRowsInto(e['state'],show)
            also=('c',)
        self.mcaCheckPick(e,show.last,now=True,also=also)     # #743 step 2: (b), and (c), blitted
        panels=e.get('panels')
        if panels is not None and fits and not whole:          # a whole draw refreshed them (mcaCheckRefresh)
            with heartbeat.section('Fit lines: live, Fit check extra panels'):
                panels.live_fits(show.fits,fits)

    def mcaLiveCheckElementDraw(self,show,e):
        """#743 ruling 2 (main man's reading of the owner's m743c, 2026-12-20): the Fit check on show while the
        elements come: (b) shows the newest fitted spectrum's element (mcaLiveBElement), blitted as a step of Play;
        (c) keeps the landed sum. A play started by hand meanwhile is stopped (it would step away from the newest);
        the live pick itself is no hand pick, so a play that waits for the stage still starts at its end."""
        import mcacheck
        if show.last_el is None or e is None or e.get('pick') is None or e['layout'] is not mcacheck.FIT_CHECK:
            return
        if not self.mcaElementsViewOn():
            return                          # the elements not shown: (b) keeps the landed sum, as mcaCheckState does
        if not (e.get('state') or {}).get('live_b'):
            e['dirty']=True                 # built before the stage drew in it (the elements view just turned on)
        if getattr(self,'mcaCheckPlaying',None) is e and self.mcaCheckTimer.isActive():
            self.mcaCheckTimer.stop()
        self.mcaCheckPick(e,int(show.last_el),stop=False,now=True)

    def mcaCheckPlayRelease(self):
        """#743 ruling 2: the elements' stage ended (mcaFitElementsAfterSum): the Fit check's play of the landed sum,
        which waited for it (mcaCheckChangedLater), starts, unless a spectrum was picked by hand meanwhile (as before
        #743, a hand pick stops the play) or the Fit check is not on show. It starts in this pass, where the stage's
        end has just redrawn the page (the landing's mcaCheckChanged, or Stop's and a drop's mcaCheckRefresh), so that
        its first step's picture and that redraw are one canvas draw, as on main, where the play started with the
        sum's redraw (test_gui_mca_check_later's count of whole draws)."""
        import mcacheck
        held=getattr(self,'mcaCheckPlayHeld',None)
        self.mcaCheckPlayHeld=None
        if held is None or getattr(self,'mcaCheckStops',0)!=held:
            return
        e=self.mcaCheckShown()
        if (e is None or e['layout'] is not mcacheck.FIT_CHECK or getattr(self,'mcaLive',None)
                or self.mcaLiveRunning() is not None):
            return
        self.mcaCheckPicked=0
        self.mcaCheckRefresh()
        self.mcaCheckPlay(e)

    def mcaLiveWait(self,show,where):
        """#743: seconds until the Elements page or Element checks on show may be drawn whole again (0: now): from the
        end of its canvas's last full render (``_lss_drawn_at``, as Play keeps MCA_CHECK_GAP_MS after a draw), at
        least as long as that render took (``_lss_draw_took``; views.mcalive.full_wait)."""
        e=self.mcaCheckShown()
        cv=e.get('canvas') if e is not None else None
        return show.wait_for_full(where,time.monotonic(),getattr(cv,'_lss_drawn_at',None),
                                  getattr(cv,'_lss_draw_took',None))

    def mcaLiveFull(self,show,where,wait=None):
        """#743: the Elements page or Element checks on show drawn whole from the live display, at its newest point.
        This happens at most once every views.mcalive.FULL_EVERY_S (1 s), and never sooner after the last one's end
        than it took (mcaLiveWait), because each is a full draw of many panels. A batch within that time is drawn by
        a single-shot timer at its end (mcaLiveCatchUp), so the newest point is never left undrawn. ``wait``:
        mcaLiveWait's, where the caller has it."""
        e=self.mcaCheckShown()
        if e is None:
            return
        e['dirty']=True
        if getattr(self,'mcaCheckPlaying',None) is e:
            self.mcaCheckTimer.stop()               # a play would step whole draws of its own, past the throttle
        if e.get('pick') is not None and show.last_el is not None:
            self.mcaCheckPicked=int(show.last_el)   # the newest fitted point (mcaCheckRefresh sets the spin box)
        if wait is None:
            wait=self.mcaLiveWait(show,where)
        if wait<=0:
            t=getattr(self,'mcaLiveTimer',None)
            if t is not None:
                t.stop()                            # drawn now with the newest point: a pending catch-up is not owed
            show.drew_full(where,time.monotonic())
            with heartbeat.section('Fit lines: live, %s drawn whole' % ('Elements page' if where=='elements' else
                                                                       'Element checks')):
                self.mcaCheckRefresh()
            return
        t=getattr(self,'mcaLiveTimer',None)
        if t is None:
            t=self.mcaLiveTimer=QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self.mcaLiveCatchUp)
        if not t.isActive():
            t.start(max(1,int(round(1000.0*wait))))

    def mcaLiveCatchUp(self):
        """#743: the throttle's timer (mcaLiveFull) ran out: the Elements page or Element checks on show drawn with
        the newest point."""
        show=self.mcaLiveShown()
        where=self.mcaLiveOnShow()
        if show is not None and where in ('elements','meta'):
            self.mcaLiveFull(show,where)

    def mcaLiveElementsAt(self,show,nums,strip):
        """#743: the Elements page's ``elements_at`` from the live display: spectrum i's elements as fitted so far
        (fitlines.elements_point on views.mcalive.LiveState.elements_data), None where they are not fitted yet."""
        d=show.elements_data()
        ents=getattr(self,'mcaElementSpectra',None) or {}

        def at(i):
            if not 0<=i<len(nums) or not show.got_el[i]:
                return None
            ent=ents.get(nums[i])
            if ent is None:
                return None
            series={el:v[0] for el,v in self.mcaElementsSeries([nums[i]],[ent],list(d.elements)).items()
                    if v[0] is not None}
            return fitlines.elements_point(d,nums[i],series,strip)
        return at

    def mcaLiveElementsNow(self,show,nums,strip):
        """#743 ruling 2: mcaLiveElementsAt for the Fit check's (b), which is blitted point by point from a state built
        once: it reads the live display as it is when called. Each spectrum's point is made once per new element
        point, not per call: (b)'s element, its words and its drawing all ask for it."""
        made={}

        def at(i):
            n=show.el_taken                 # a point sent again for the same spectrum counts too
            if made.get('n')!=n:
                made.clear()
                made.update(n=n,at=self.mcaLiveElementsAt(show,nums,strip))
            if i not in made:
                made[i]=made['at'](i)
            return made[i]
        return at

    def mcaLiveBElement(self,show,at,i):
        """#743 ruling 2 (main man's reading of the owner's m743c, 2026-12-20): (element, why) panel (b) shows for
        spectrum ``i`` while the elements come: the element last clicked on the Elements page (mcaElementsPanelClicked),
        where it is fitted there, else the element with the most counts in its spectrum at ``i``; (None, '') where none
        is fitted at ``i``. ``at``: the live elements_at."""
        point=at(i)
        series=(point or {}).get('series') or {}
        if not series:
            return None,''
        clicked=getattr(self,'mcaCheckElementClicked',None)
        if clicked in series:
            return clicked,'last clicked'
        counts={el:float(np.nansum(np.asarray(d,float)[:,1])) for el,d in series.items()}
        return max(counts,key=counts.get),'most counts'

    def mcaLiveRowsInto(self,st,show):
        """#743: the Fit check's (c) from the live display, in fitlines.check_fits' columns: Fit lines' rows so far
        (NaN where a spectrum is not fitted yet), XeRay's beside, and the window sum less side bands in the first
        reader's fit's window (made once). Nothing before the first point."""
        if not show.got_sum.any():
            return st
        rows=show.rows()
        if show.net is None:
            f=next((g for g,r in zip(show.fits,show.reader) if r and getattr(g,'window',None)),None)
            if f is not None:
                show.net=np.array([fluorescence.window_net(d,*f.window)[0] for d in st['spectra']])
        st['rows']=dict(y=rows[:,3],dy=rows[:,4],xeray=rows[:,5],net=show.net)
        fitlines.check_x(st,rows,self.ui.mcaXAxisComboBox.currentIndex())
        return st

    @heartbeat.timed('Fit lines: live, result pane')
    def mcaLivePaneDraw(self,show,full=False,draw=True,keep_fixed=False):
        """#743: the result pane from the live display (while it is on show, or from updateMcaIntPlot). In Fit lines'
        sum stage its rows so far replace the results' (views.mcalive.pane_series); the title says how far it has
        got, or the stopped mark. The artists are made once and then moved in place (views.mcalive.PaneLive). It
        never goes through updateMcaIntPlot, which reads the results and redraws the Fit check too. ``full``: the
        axes made anew (a switch to the pane, a Stop). ``keep_fixed``: a fixed range of Plot options applies, as in
        updateMcaIntPlot."""
        import mplwidget
        from views import mcalive
        canvas=self.ui.mcaIntPlotMplWidget.canvas
        ax=canvas.ax
        idx=min(max(self.ui.mcaXAxisComboBox.currentIndex(),0),2)
        rows=show.rows()
        x=rows[:,idx]
        on=self.mcaElementsViewOn()
        series=mcalive.pane_series(show,rows,on,self.mcaElementsView if on else {})
        keys=[s[0] for s in series]
        if not show.owns_pane() and not series:
            return                          # the elements' stage draws nothing here yet: the results pane is left as is
        pane=getattr(self,'mcaLivePane',None)
        if pane is None:
            pane=self.mcaLivePane=mcalive.PaneLive()
        if show.owns_pane() and (full or not pane.attached(ax,keys)):
            canvas.lower_axes(False)
            ax.clear()
            if not keep_fixed:
                mplwidget.skip_fixed_ranges(ax)
            ax.set_ylabel('Integral Intensity')
            ax.set_xlabel(fitlines.X_LABELS[idx])
            pane.build(ax,x,series)
            V.legend(ax,loc=2)
        elif not pane.attached(ax,keys):
            pane.build(ax,x,series)
            V.legend(ax,loc=2)
        else:
            pane.update(x,series)
        ax.set_title(show.note(),fontsize='small')
        if not pane.zoomed(ax):             # the user's zoom or pan mid-run is kept until the next whole draw (M7)
            pane.autoscale(ax)
        show.dirty['pane']=False
        show.pane_drawn=True
        if draw:
            canvas.draw_idle()

    def mcaLivePaneCatchUp(self):
        """#743 (b), at the top of mcaCheckRefresh (every sub-tab or tab switch): the result pane drawn from the live
        display if it is on show and points came while it was hidden. It also keeps the Fit check's header mark
        current."""
        self.mcaLiveLabelRefresh()
        show=self.mcaLiveShown()
        if show is not None and show.dirty.get('pane') and (show.owns_pane() or show.has_elements()) \
                and self.mcaLiveOnShow()=='pane':
            self.mcaLivePaneDraw(show,full=True)

    def mcaLivePaneRestore(self,check=True):
        """#743: the result pane drawn from the results again (the live display dropped), the Fit check held: with no
        rows yet, the pane emptied (updateMcaIntPlot would say there is nothing to draw). ``check`` False: the Fit
        check is not marked nor its play stopped (updateMcaIntPlot's ``check``)."""
        rows=getattr(self,'mcaIntData',None)
        if rows is not None and len(rows):
            with self.mcaCheckHolding():
                self.updateMcaIntPlot(check=check)
            return
        canvas=self.ui.mcaIntPlotMplWidget.canvas
        canvas.lower_axes(False)
        canvas.ax.clear()
        canvas.draw_idle()

    def mcaLiveStopped(self):
        """#743 (e), the owner's answer: Stop came. What was drawn stays, marked "stopped at k of n — not saved", until
        the next Fit lines, another file or new rows (mcaLiveShown). The mark is in the result pane's title, the Fit
        check's header and its (b), and the Elements and Element checks pages where their points came (a Stop in the
        sum's stage under 'two-models' leaves them the last run's per-element fits, unmarked). Nothing is written:
        the results are untouched. Returns the live display, or None where there was none."""
        show=self.mcaLiveShown()
        if show is None:
            return None
        if not self.mcaLiveStop(show):
            return None                     # rows made anew while it ran: it gave way (the backlog's B1)
        show.sum_word=self.mcaSumSavedWord()    # the elements' mark ends "the sum is saved" or "... kept" (ruling 1)
        show.dirty['pane']=True
        for e in getattr(self,'mcaCheckPages',[]):
            # the elements' stage: a Fit check whose (b) showed an element (ruling 2) goes back to the landed sum's
            # own fit; one that showed nothing of the stage (the Elements view off) is left as it is, its play too
            if show.owns_pane() or self.mcaLiveKind(e)!='check' or (e.get('state') or {}).get('live_b'):
                e['dirty']=True
        t=getattr(self,'mcaLiveTimer',None)
        if t is not None:
            t.stop()
        self.mcaLiveLabelRefresh()
        where=self.mcaLiveOnShow()
        if where=='pane' and (show.owns_pane() or show.has_elements()):
            self.mcaLivePaneDraw(show,full=True)
        elif where in ('check','elements','meta') and not show.owns_pane():
            self.mcaCheckRefresh()          # the elements' stage: no mcaLiveEnd follows (a page not marked: nothing)
        return show

    def mcaSumSavedWord(self):
        """#743 ruling 1: 'saved' where the automatic save after Fit lines writes the sum to the workbook (on in
        Preferences > Saving, a SPEC file open, the workbook's write access held), else 'kept': the sum is in the
        window but nothing saves it. The last word of the elements' stopped mark and notice."""
        lk=getattr(self,'readerLock',None)
        on=(bool(self.prefs.get('auto_save',True)) and not getattr(self,'suppressAutoSave',False)
            and bool(getattr(self,'specFileName',None)) and not (lk is not None and not lk.writable))
        return 'saved' if on else 'kept'

    def mcaLiveStop(self,show):
        """#743 (e): live display ``show`` stops (Stop pressed, or the job's Cancelled): the count drawn is kept. In
        the sum's stage it now stands over the rows on show (``rows_then``), however they changed while it ran, so
        that rows made anew after Stop take its place, not those made before (the final review's M2). Where the rows
        were made anew while it ran (Sum All, a merge: mcaLiveRowsAnew), it gives way instead: it is dropped and the
        new rows drawn, so that a stopped run is never drawn beside another sum's list (the backlog's B1). Returns
        False where it gave way, else True."""
        if show.stopped is None and show.stage=='sum':
            if show.rows_anew:
                show.stop()
                if getattr(self,'mcaLiveShow',None) is show:
                    self.mcaLiveClear(redraw=True)
                return False
            show.rows_then=getattr(self,'mcaIntData',None)
        show.stop()
        return True

    def mcaLiveRowsAnew(self):
        """#743, the backlog's B1: the result rows were made anew (Sum All, a merge) while Fit lines runs in the sum's
        stage. The display goes on filling in (the final review's M2), and gives way at Stop (mcaLiveStop). A row
        deleted from the list does not count: Stop keeps the mark over the rows left."""
        show=self.mcaLiveRunning()
        if show is not None and show.owns_pane():
            show.rows_anew=True

    def mcaLiveClear(self,redraw=False,pages=True):
        """#743: the live display dropped (its run landed or failed, or it gives way to a new run or another file):
        the results are drawn as they are. ``redraw``: the result pane redrawn now if the live display drew on it,
        and with ``pages`` the sub-tab on show (every page is marked to be redrawn). Dropped in the elements' stage,
        the Fit check's (b) goes back to the landed sum's own fit (#743 ruling 2), and its play that waited starts
        when the stage returns (mcaFitElementsAfterSum)."""
        show=getattr(self,'mcaLiveShow',None)
        self.mcaLiveShow=None
        t=getattr(self,'mcaLiveTimer',None)
        if t is not None:
            t.stop()
        self.mcaLiveLabelRefresh()
        if show is None:
            return
        # the elements' stage dropped: a Fit check whose (b) showed nothing of it is left as it is, its play too (M8)
        keep=not show.owns_pane()
        for e in getattr(self,'mcaCheckPages',[]):
            if not (keep and self.mcaLiveKind(e)=='check' and not (e.get('state') or {}).get('live_b')):
                e['dirty']=True
        if not redraw:
            return
        if show.pane_drawn:
            self.mcaLivePaneRestore(check=not keep)     # the Fit check is this method's (marked above), not the pane's
        if pages:
            self.mcaCheckRefresh()

    def mcaLiveLandSum(self,elements_next):
        """#743: Fit lines' sum landed. Its rows are drawn as results from now on. The live display stays for the
        elements' stage that follows (``elements_next``; under 'per-element' it already holds their points), else
        it is dropped. Called once ``mcaIntData`` holds the new rows, before they are drawn."""
        show=getattr(self,'mcaLiveShow',None)
        if show is None:
            return
        if not elements_next or show.stopped is not None:     # a result that landed after Stop is not "not saved"
            self.mcaLiveClear()
            return
        show.land_sum(self.mcaIntData)

    def mcaLiveLabelRefresh(self):
        """#743 (e): the Fit check's header says the stopped mark while a run stopped in its sum stage is on show;
        (d): while the recommended fit runs in its sum stage, the method tried and that the method is chosen at the
        end; else nothing."""
        lab=getattr(self,'mcaCheckLiveLabel',None)
        if lab is None:
            return
        show=self.mcaLiveShown()
        text=''
        if show is not None and show.owns_pane():
            text=show.note() if show.stopped is not None else show.trying_note()
        if lab.text()!=text:
            lab.setText(text)

    def mcaLiveCheckState(self,st,show,running):
        """#743: the Fit check's state from the live display: its fits so far (while running, XeRay's until the
        reader's comes; after Stop, the reader's alone), with (b) saying "fitting..." or the stopped mark, and no
        partner."""
        note=show.note()
        if running:
            st.update(fits=show.fits,live=True,partner_why='Fit lines is running',
                      rows_why=show.note())     # (c) before the first point: the live words, not "run Fit lines"
        else:
            st.update(fits=show.shown_fits(),live=False,stopped=note,partner_why=note)
        st['j']=0                           # the line first in each fit (fitcore's engine result; the extra panels)
        self.mcaLiveRowsInto(st,show)
        return st

    def heartbeatPending(self):
        """#743's heartbeat (views.heartbeat, a developer's instrument): True while something of a Fit lines run is
        still to come after mcaFitLines returned (its automatic save, the Fit check's play, the partner areas' worker
        and their redraw), so that the run's recording waits for it. #828 (b): and the opening's MCA spectra count
        job, so that its landing is recorded in the opening's run."""
        t=getattr(self,'mcaCheckTimer',None)
        try:
            playing=t is not None and t.isActive()
        except RuntimeError:            # the window is being deleted
            playing=False
        return (bool(getattr(self,'autoSavePending',None)) or playing or getattr(self,'mcaPartnerJob',None) is not None
                or bool(getattr(self,'mcaCheckLaterCalls',None))      # #743 step 3: a Fit check redraw to come
                or getattr(self,'mcaCount',None) is not None)         # #828 (b): the counts still to land

    def heartbeatLabels(self):
        """#743's heartbeat: the plots' names for its sections ({canvas or view: name}); the others are named by
        their object names."""
        out={}
        tabs=getattr(self,'mcaSubTabs',None)
        for e in getattr(self,'mcaCheckPages',None) or []:
            name=tabs.tabText(tabs.indexOf(e['page'])) if tabs is not None else ''
            out[e['canvas']]='MCA %s' % (name or 'check page')
        mw=getattr(self.ui,'mcaIntPlotMplWidget',None)
        if mw is not None:
            out[mw.canvas]='MCA result pane'
        sp=getattr(self,'mcaSpectra',None)
        if sp is not None:
            out[sp.glw]='MCA spectra (pyqtgraph)'
        return out

    def mcaIntRowClicked(self,row):
        """A click on result row ``row`` shows that spectrum's fit in the Fit check, as its spectrum box does (owner,
        2026-12-08). The row's frame names the spectrum; a merged row, which is no one spectrum, shows nothing new."""
        rows=getattr(self,'mcaIntData',None)
        if rows is None or not 0<=row<len(rows):
            return
        try:
            n=int(round(float(rows[row][0])))-1          # the frame is the spectrum's number + 1
        except (TypeError,ValueError,IndexError):
            return
        cur=self.mcaFitsCurrent()
        nums=list(cur['nums']) if cur else [m for m in (getattr(self,'selectedMcaScanNums',None) or [])
                                             if m in (getattr(self,'nomMcaData',None) or {})]
        if n not in nums or abs(float(rows[row][0])-(n+1))>1e-9:
            return
        e=self.mcaShowFitCheck()
        if e is None:
            return
        self.mcaCheckRefresh()
        self.mcaCheckPick(e,nums.index(n))

    def mcaFitsCurrent(self):
        """Fit lines' results when they still belong to the spectra on show (the same spectra, the same values)."""
        fc=getattr(self,'mcaFitCurves',None)
        lf=getattr(self,'mcaLineFits',None)
        xr=getattr(self,'mcaXeRayFits',None)
        if not fc or xr is None:
            return None
        nums=list(xr[1])
        for n in nums:
            d=self.nomMcaData.get(n) if isinstance(getattr(self,'nomMcaData',None),dict) else None
            if d is None or not np.array_equal(np.asarray(d,float),fc['spectra'].get(n)):
                return None
        return dict(nums=nums,xeray=list(xr[0]),ref=lf[0] if lf else None,each=list(lf[1]) if lf else [],
                    j=getattr(self,'mcaLineJ',None))

    def mcaCheckState(self,e=None):
        """The shared state of the MCA layouts (mcacheck): the selected spectra as fitted (keV, escapes stripped as
        Fit lines strips them), their sum, Fit lines' fits, the windows and markers, the result rows with XeRay and a
        side-band window sum beside them, and the partner line's ratio. None without spectra."""
        if e is not None and e.get('pages'):    # the meta pages draw a state of their own (#570)
            return self.mcaCompareState() if e.get('compare') else self.mcaMetaState()
        live=bool(getattr(self,'mcaLive',None))    # Fit lines' sum running: its fits so far, not the last run's
        run=getattr(self,'mcaLiveShow',None) if live else None
        show=None if live else self.mcaLiveShown()
        stopped=show if show is not None and show.stopped is not None and show.owns_pane() else None    # #743 (e)
        cur=None if (live or stopped is not None) else self.mcaFitsCurrent()
        nums=run.nums if run is not None else stopped.nums if stopped is not None else cur['nums'] if cur else [
            n for n in (getattr(self,'selectedMcaScanNums',None) or []) if n in (getattr(self,'nomMcaData',None) or {})]
        if not nums:
            return None
        lf=getattr(self,'mcaLinesFit',None) or {}
        strip=fitlines.check_strip(lf,self.mcaLineOptions().get('strip_escape',True))   # as the fit saw them (#366)
        try:
            qc=float(self.ui.refQcLineEdit.text())
        except (ValueError,AttributeError):
            qc=None
        st=fitlines.check_base([self.mcaKeV(n) for n in nums],nums,[self.mcaPar[n]['Q'][2] for n in nums],
                               [getattr(self,'mcaScanOf',{}).get(n) for n in nums],k=self.mcaTabScale(),
                               beam_kev=self.mcaBeamEnergy()[0],qc=qc,strip=strip)
        spectra=st['spectra']
        on=self.mcaElementsViewOn()
        st.update(elements_at=(lambda i,nums=nums,strip=strip:self.mcaElementsPoint(nums[i],strip)) if on else None,
                  elements_stale=(lambda i,nums=nums:(self.mcaElementsStale(nums[i]) or '') if 0<=i<len(nums) else '')
                  if on else None,
                  method=self.mcaElementsMethodText(),b_element=getattr(self,'mcaCheckElement',None),nums=nums,
                  picked=self.mcaCheckPicked,elements_off=self.mcaElementsTabsOn() and not on)   # says so (#738)
        import mcacheck
        lr=self.mcaLiveRunning()
        if (on and lr is not None and lr.stage=='elements' and e is not None and e['layout'] is mcacheck.FIT_CHECK
                and list(nums)==list(lr.nums)):     # the run's own spectra, in its order (live points are by k)
            # #743 ruling 2 (main man's reading of the owner's m743c, 2026-12-20): while the elements come, (b) shows
            # an element's fit at the newest fitted point; (c) and the rest keep the landed sum
            at=self.mcaLiveElementsNow(lr,nums,strip)
            st.update(elements_at=at,elements_stale=lambda i:'',method=lr.note,live_b=True,
                      b_element=lambda i:self.mcaLiveBElement(lr,at,i)[0],
                      b_why=lambda i:self.mcaLiveBElement(lr,at,i)[1])
            if lr.last_el is not None and not lr.got_el[min(max(self.mcaCheckPicked,0),len(lr.got_el)-1)]:
                self.mcaCheckPicked=int(lr.last_el)         # shown mid-run: the newest fitted spectrum
                st['picked']=self.mcaCheckPicked
        lv=self.mcaLiveShown()
        if on and lv is not None and lv.has_elements() and (e is None or e['layout'] is mcacheck.ELEMENTS):
            # #743: the Elements page from the live display
            note=lv.note()
            st.update(elements_at=self.mcaLiveElementsAt(lv,nums,strip),elements_stale=lambda i:'',method=note,
                      live_note=note)
            if e is not None and lv.last_el is not None:
                if not lv.got_el[min(max(self.mcaCheckPicked,0),len(lv.got_el)-1)]:
                    self.mcaCheckPicked=int(lv.last_el)     # a switch to the page mid-run: the newest fitted spectrum
                    st['picked']=self.mcaCheckPicked
                lv.drew_full('elements',time.monotonic())   # drawn whole now: the next point waits its turn
        if live:
            if run is None:                 # its live display was dropped (another file): no fits to show, none frozen
                st.update(fits=[None]*len(nums),live=True,partner_why='Fit lines is running')
                return st
            return self.mcaLiveCheckState(st,run,True)
        if stopped is not None:
            return self.mcaLiveCheckState(st,stopped,False)
        half=(e['half'].value() if e and e.get('half') is not None else 300.0)/1000.0
        pending=[]

        def partner(pl,h,fw,c):
            out=self.mcaPartnerFits(nums,spectra,pl,h,fw,c,e=e)
            if out is self.PARTNER_PENDING:     # #743: a worker computes them; check_fits takes it as no number yet
                pending.append(pl)
                return None
            return out
        st=fitlines.check_fits(st,cur['each'] if cur else None,cur['j'] if cur else None,
                               getattr(self,'mcaIntData',[]) or [],self.ui.mcaXAxisComboBox.currentIndex(),half,
                               partner,target=lf.get('target'))     # #738 A2: a pinned Target's partner
        if pending:                             # said as still to come in panel (d), never as a fit with no number
            pl=pending[0]
            st['partner_why']=self.mcaPartnerWhy(pl)
            st['partner_pending']=True
        return st

    def mcaPartnerWhy(self,pl):
        """What panel (d) says while the partner areas of ``pl`` (fluorescence.partner_line's dict) are to come (#743):
        that their fit waits, while its worker has not started because the window waits for other work (the
        per-element fits that follow Fit lines' sum: mcaPartnerHeld; another job: its name), else that it runs (its
        worker starts at the next tick of the partner timer, mcaPartnerPoll)."""
        job=getattr(self,'mcaPartnerJob',None)
        fit='the %s fit at %.4g keV' % (pl['partner'],pl['partner_kev'])
        ratio='the %s/%s ratio is drawn here when' % (pl['partner'],pl['main'])
        if job is None or job.get('task') is None:
            held=getattr(self,'mcaPartnerHeld',None)
            if held:
                return '%s waits for %s; %s they are done' % (fit,held,ratio)
            if getattr(self,'waitingForTask',0):
                names=sorted(getattr(self,'backgroundLabels',None) or [])
                return '%s waits for %s; %s it is done' % (fit,', '.join(names) or 'the work under way',ratio)
        return '%s is running; %s it is done' % (fit,ratio)

    # #743: the partner areas (one fitlines.partner_areas call, about 1 s on a real scan) are computed by a worker,
    # a process of its own when worker processes are on (lss_core.procjob, as Fit lines: the fit's Python loops
    # would hold the GIL on a thread), else a thread. The window asks (mcaPartnerFits), draws the Fit check without
    # the partner meanwhile, and redraws it once they arrive (mcaPartnerPoll). The worker starts at the timer's next
    # tick, not inside the drawing that asked, and never while the window waits for other work (waitingForTask): Fit
    # lines' per-element stage, which follows the Fit check's first drawing at once, keeps the spare process
    # (procjob.WARM) that it would otherwise have to wait for.
    PARTNER_PENDING=object()        # mcaPartnerFits' answer while the worker runs
    MCA_PARTNER_POLL_MS=30          # ms between two looks for the worker's result
    PARTNER_LABEL='Fit check: partner areas'

    def mcaPartnerFits(self,nums,spectra,pl,half,main_fwhm,main_kev,e=None):
        """The partner line's areas and errors per spectrum, by Fit lines' fit in its own window (cached), or None
        (the fit: lss_core.fitlines.partner_areas, #399, on the spectra as read, not ``spectra`` as shown).
        #743: computed by a worker (mcaPartnerAsk); PARTNER_PENDING until its result is taken (mcaPartnerTake).
        A second ask for the same key while it runs starts no second worker. ``e``: the page that asks (its partner
        box is checked when the result comes)."""
        fits=getattr(self,'mcaLineFits',None)
        key=(id(fits),pl['element'],round(half,6))
        if key in self.mcaCheckCache:
            return self.mcaCheckCache[key]
        job=getattr(self,'mcaPartnerJob',None)
        same=job is not None and job['key']==key and job['fits'] is fits and job['nums']==list(nums)
        if same and job['task'] is not None and job['task'].done:   # done, not yet looked at: taken now, drawn now
            self.mcaPartnerTake()
            if key in self.mcaCheckCache:
                return self.mcaCheckCache[key]
            same=False
        if not same:
            self.mcaPartnerAsk(key,nums,pl,half,main_fwhm,main_kev,e)
        return self.PARTNER_PENDING

    def mcaPartnerAsk(self,key,nums,pl,half,main_fwhm,main_kev,e):
        """The request for ``key`` (mcaPartnerFits' cache key), with fitlines.partner_areas' arguments as the window
        passed them before #743; its worker starts at the timer's next tick (mcaPartnerPoll). A request for another
        key is dropped first. Each request has a generation of its own: a result whose generation is no longer the
        current one is dropped."""
        self.mcaPartnerDrop()
        lf=dict(getattr(self,'mcaLinesFit',None) or {})     # a copy: the worker never sees the window's own dict
        args=([self.mcaKeV(n) for n in nums],pl,half,main_fwhm,main_kev,lf,self.mcaFitOptions)
        self.mcaPartnerJob=dict(key=key,gen=self.mcaPartnerGen,task=None,args=args,
                                fits=getattr(self,'mcaLineFits',None),nums=list(nums),page=e)
        timer=getattr(self,'mcaPartnerTimer',None)
        if timer is None:
            timer=self.mcaPartnerTimer=QTimer(self)
            timer.timeout.connect(self.mcaPartnerPoll)
        timer.start(self.MCA_PARTNER_POLL_MS)

    def mcaPartnerStart(self,job):
        """Start ``job``'s worker (procjob.partner_areas: fitlines.partner_areas, unchanged), with no status-bar line."""
        self.mcaPartnerHeld=None                    # whatever held it is over (a stage that ended without saying so)
        job['task']=procjob.start(procjob.partner_areas,job.pop('args'),label=self.PARTNER_LABEL,
                                  progress=progressmod.Progress(self.PARTNER_LABEL,track=False))

    def mcaPartnerDrop(self):
        """Drop the partner request under way, if any (a new request, a new Fit lines run, its end, the window's
        close): the generation moves on, so that its result is never used; a process is ended, a thread ends by
        itself."""
        self.mcaPartnerGen=getattr(self,'mcaPartnerGen',0)+1
        job=getattr(self,'mcaPartnerJob',None)
        self.mcaPartnerJob=None
        timer=getattr(self,'mcaPartnerTimer',None)
        if timer is not None:
            try:
                timer.stop()
            except RuntimeError:            # the window is being deleted
                pass
        t=job['task'] if job is not None else None
        if t is not None and not t.done:
            (t.kill if hasattr(t,'kill') else t.cancel)()

    def mcaPartnerCurrent(self,job):
        """Whether ``job``'s result still belongs to what the Fit check shows: its generation the current one, no Fit
        lines running, the same fits of the same spectra, and the asking page's partner window the same."""
        if job.get('gen')!=getattr(self,'mcaPartnerGen',None) or getattr(self,'mcaLive',None):
            return False
        if job['fits'] is not getattr(self,'mcaLineFits',None):
            return False
        cur=self.mcaFitsCurrent()
        if cur is None or list(cur['nums'])!=job['nums']:
            return False
        e=job.get('page')
        box=e.get('half') if e else None
        try:
            half=(box.value() if box is not None else 300.0)/1000.0
        except RuntimeError:                # the box is being deleted with the window
            return False
        return round(half,6)==job['key'][2]

    def mcaPartnerTake(self):
        """The worker's result, once it is done, cached under its key when it is still current (mcaPartnerCurrent),
        else dropped; True when cached. A failed fit (fitlines.FAILURES) is cached as None and logged, as before
        #743; a worker process that ended without a result (procjob.JobFailed) too, at WARNING. Any other error is
        a bug, raised here, on the window's thread, as the call on it raised before #743 (the excepthook shows it),
        after None is cached so that the Fit check says no number rather than asking again."""
        job=getattr(self,'mcaPartnerJob',None)
        task=job['task'] if job is not None else None
        if task is None or not task.done:
            return False
        self.mcaPartnerJob=None
        timer=getattr(self,'mcaPartnerTimer',None)
        if timer is not None:
            timer.stop()
        if isinstance(task.error,progressmod.Cancelled) or not self.mcaPartnerCurrent(job):
            return False
        out=None
        if task.error is None:
            out=task.result
        elif isinstance(task.error,procjob.JobFailed):
            self.log.warning('Fit check: the partner fit\'s process ended without a result',exc_info=task.error)
        elif isinstance(task.error,fitlines.FAILURES):
            self.log.info('Fit check: the partner fit failed',exc_info=task.error)
        self.mcaCheckCache={job['key']:out}
        for p in getattr(self,'mcaCheckPages',[]):    # a refresh that takes it: the other pages that show it as
            if (p.get('state') or {}).get('partner_pending'):     # still to come are drawn again when shown
                p['dirty']=True
        if task.error is not None and not isinstance(task.error,fitlines.FAILURES):
            raise task.error
        return True

    @heartbeat.timed('Fit check: partner areas started or arrived (Fit check redrawn)')
    def mcaPartnerPoll(self,force=False):
        """The partner request's timer: its worker started (mcaPartnerStart) if it is still current, else the request
        dropped; once the worker is done, its result taken (mcaPartnerTake). Either way the pages that showed the
        partner as still to come are then redrawn, the one on show now (a request dropped: they ask again for what
        they show now). Nothing while the window waits for other work (waitingForTask), whose events would redraw in
        the middle of it, unless ``force`` (mcaPartnerWait)."""
        job=getattr(self,'mcaPartnerJob',None)
        if job is None:
            timer=getattr(self,'mcaPartnerTimer',None)
            if timer is not None:
                timer.stop()
            return
        if getattr(self,'waitingForTask',0) and not force:
            return
        if job['task'] is None:
            if self.mcaPartnerCurrent(job):
                self.mcaPartnerStart(job)
                return
            self.mcaPartnerDrop()
        elif not job['task'].done:
            return
        else:
            try:
                self.mcaPartnerTake()           # an error that is a bug is raised from here, the timer's slot
            finally:
                self.mcaPartnerRedraw()
            return
        self.mcaPartnerRedraw()

    def mcaPartnerRedraw(self):
        """The pages that show the partner as still to come are to be redrawn; the one on show now."""
        for p in getattr(self,'mcaCheckPages',[]):
            if (p.get('state') or {}).get('partner_pending'):
                p['dirty']=True
        # the whole page, not (d) alone: the layout engine moves the other panels once (d) has its labels, ticks and
        # title (#743 step 2, measured on the synthetic series), so a part redraw would not show what a full one shows
        self.mcaCheckRefresh(panels=False)
        timer=getattr(self,'mcaCheckTimer',None)
        e=getattr(self,'mcaCheckPlaying',None)
        if timer is not None and timer.isActive() and e:
            # the areas arrived during Play: the page's full drawing is done now and the next step armed again
            # MCA_CHECK_GAP_MS after it, as mcaCheckStep arms it after its own drawing, so that the step armed before
            # does not fire as soon as this drawing ends and the window keeps its time between the two (#743)
            cv=e.get('canvas')
            if cv is not None and getattr(cv,'_draw_pending',False):
                cv.draw()
                cv.update()
            timer.start(self.MCA_CHECK_GAP_MS)

    def mcaPartnerWait(self,timeout=120.0):
        """Wait for the partner request under way, if any (started now if it waits for the timer), and take and draw
        its result (mcaPartnerPoll), until none is left or ``timeout`` s have passed: for callers that read the
        settled Fit check at once (tests). Waits without handling events: the worker needs none. True when none is
        left (settled), False when ``timeout`` passed first. The Fit check's redraws still to come (mcaCheckLater, #743
        step 3) are made first (mcaCheckSettle): they may ask for the partner areas."""
        self.mcaCheckSettle()
        end=time.monotonic()+timeout
        while getattr(self,'mcaPartnerJob',None) is not None and time.monotonic()<end:
            job=self.mcaPartnerJob
            if job['task'] is None:
                self.mcaPartnerPoll(force=True)
                continue
            job['task'].wait(max(0.0,end-time.monotonic()))
            self.mcaPartnerPoll(force=True)
        return getattr(self,'mcaPartnerJob',None) is None

    def mcaPymcaFit(self,data,both,o):
        """PyMca beside the reader's fit when the preference says so (the owner, 2026-11-29: an option only;
        lss_core.fitcore.xrf_pymca): dict(fits, group, notes, frames) for the rows just made, or None."""
        if not self.prefs.get('mca_pymca_beside',False):
            return None
        from lss_core import experiment as expmod
        from lss_core.fitcore import xrf_pymca
        if not xrf_pymca.available():
            self.notify('Fit lines: PyMca beside is on, but PyMca5 is not installed (pip install PyMca5).',
                        title='Fit lines')
            return None
        centre=o.centres[0] if o.centres else expmod.ref_centre(both)
        try:
            res=xrf_pymca.fit_spectra(data,[r[2] for r in self.mcaIntData],centre_kev=centre,
                                      mode='each' if self.prefs.get('mca_pymca_each',False) else 'series')
        except Exception as e:       # PyMca's own failure: said, the reader's fit stands
            self.log.info('PyMca beside failed',exc_info=True)
            self.notify('Fit lines: PyMca beside failed (%s); the reader\'s fit stands.' % e,title='Fit lines')
            return None
        res['frames']=[r[0] for r in self.mcaIntData]
        n=sum(f is not None for f in res['fits'])
        self.notify('Fit lines: PyMca beside, %s, %d of %d spectra (%s). Its error bars run up to about 1.4x too '
                    'small (C78).' % (res['group'] or 'no element found',n,len(res['fits']),'; '.join(res['notes'])),
                    title='Fit lines',level='info')
        return res

    def mcaPymcaAligned(self):
        """PyMca's fits when the rows on show are still the ones they were made for (a merge or a removed row
        hides them), else None."""
        p=getattr(self,'mcaPymca',None)
        if not p or not p.get('group'):
            return None
        try:
            frames=[r[0] for r in self.mcaIntData]
        except (TypeError,IndexError):
            return None
        return p['fits'] if frames==p['frames'] else None

    def mcaFitSummary(self):
        if self.mcaLineFits is None:
            return 'not fitted yet'
        ref,each,nums=self.mcaLineFits
        return 'Sum of %d spectra: %s' % (len(each),ref.summary())

    def showMcaFitOptions(self):
        """The MCA tab's "Fit options..." (#738 Task 5b): the MCA tab and its Fit setup sub-tab brought forward,
        showing the settings now (options set elsewhere, by a script or a restored workbook, taken in first). The
        docked Fit options panel (views/mcapresetpanel.py, #636) it showed until then is gone: the sub-tab holds all
        it held."""
        tab=getattr(self,'mcaFitSetup',None)
        if tab is None:
            return
        self.ui.PlotWidget.setCurrentWidget(self.ui.mcaTab)
        self.mcaSubTabs.setCurrentWidget(tab)
        self.mcaFitSetupRefresh()

    def mcaScanTauNow(self):
        """#421's per-scan check on show: the ScanTau Fit lines' per-element stage made (mcaFitElementsAfterSum), while
        the per-element result it was read from (mcaElementsData) is still the one kept; else None."""
        kept=getattr(self,'mcaScanTau',None)
        if kept is None or kept[0] is not getattr(self,'mcaElementsData',None):
            return None
        return kept[1]

    def mcaPileupEnts(self,nums=None):
        """#421: per spectrum ``nums`` (None: every one listed) its (ElementSpectra, point), None where it has none:
        what fitlines.pileup_for and pileup_wanted read the rates and the detector from (None for a single-element
        file, or one read as a sum only); the same whatever the preference 'mca_elements', so that the preference
        never changes the sum."""
        m=getattr(self,'mcaRateSpectra',None) or {}
        return [m.get(n) for n in (sorted(m) if nums is None else nums)]

    def mcaPileupTimes(self,nums):
        """#728: per spectrum ``nums`` when its point began counting (Unix s, the SPEC file's times: scanTimes), NaN
        where unknown: kept with the pile-up correction for the per-scan check's drift term (lss_core.pileup.scan_tau)."""
        m=getattr(self,'mcaRateSpectra',None) or {}
        scans=getattr(self,'mcaScanOf',None) or {}
        out=np.full(len(nums),np.nan)
        for i,n in enumerate(nums):
            x,scan=m.get(n),scans.get(n)
            if x is None or scan is None:
                continue
            try:
                t=self.scanTimes(scan)                  # optional: without times the check reads as before
            except (ValueError,KeyError,TypeError,IndexError,AttributeError):
                self.log.info('Fit lines: no point times for scan %s',scan,exc_info=True)
                continue
            start=getattr(t,'start',None) if t is not None else None
            if start is not None and 0<=x[1]<len(start):
                out[i]=start[x[1]]
        return out

    def mcaPileupState(self):
        """#421: what the Fit options' pile-up row shows: dict(mode: 'auto', True or False, as set; wanted: whether the
        next Fit lines corrects the spectra listed (fitlines.pileup_wanted); tau, sigma: typed, us, or None)."""
        lo=self.mcaLineOptions()
        return dict(mode=fitlines.pileup_mode(lo),wanted=fitlines.pileup_wanted(lo,self.mcaPileupEnts()),
                    tau=lo.get('pileup_tau_us'),sigma=lo.get('pileup_sigma_tau_us'))

    def mcaSetPileup(self,mode=None,tau=None,sigma=None):
        """#421: the pile-up row changed (only the keyword given): ``mode`` 'auto' (the key dropped: the default), True
        or False; ``tau``, ``sigma`` in us (0: measured; None: not changed). Kept in the preference mca_line_options."""
        lo=dict(self.prefs.get('mca_line_options') or {})
        if mode is not None:
            if mode=='auto':
                lo.pop('pileup',None)
            else:
                lo['pileup']=bool(mode)
        for key,v in (('pileup_tau_us',tau),('pileup_sigma_tau_us',sigma)):
            if v is not None:
                if v:
                    lo[key]=float(v)
                else:
                    lo.pop(key,None)
        self.setPreference('mca_line_options',lo)

    def mcaPresetInitial(self):
        """(preset, base) at the start: the kept preset; else the options kept before presets, with the line and
        background of the default where it can be fitted (since #640; mcapresets.from_legacy), so that sum options a
        user changed are kept and show as "(modified)". The base is (kind, id or user name)."""
        kept=self.prefs.get('mca_preset')
        if isinstance(kept,dict):
            p=mcapresets.validate(kept)[0]
        else:
            p=mcapresets.from_legacy(self.prefs.get('mca_fit'),self.prefs.get('mca_line_options'))
        m=p['meta']
        if m.get('kind')=='user' and m.get('name') in (self.prefs.get('mca_presets') or {}):
            return p,('user',m['name'])
        return p,('built-in',m.get('id') if mcapresets.built_in(m.get('id') or '') else mcapresets.start_id())

    def mcaPresetSync(self):
        """Where the FitOptions or the kept line options were set elsewhere (a workbook's settings restored, a
        script), the preset's sum fit takes them; its base stays. The sum's terms are compared and taken with the
        rest (``FitOptions.terms``, fitted as they are since 2026-12-14): the FitOptions' terms, else its background's
        order. The preset's own list is kept only where both the background and the terms in force are the ones it
        gave, so terms set elsewhere are never put back to old ones."""
        fields,lo,_,_=mcapresets.to_legacy(self.mcaPreset)
        now=self.mcaLineOptions()
        o=self.mcaFitOptions
        in_force={k:getattr(o,k) for k in fields}
        in_force['terms']=None if o.terms is None else tuple(o.terms)      # a script may set a list
        if all(in_force[k]==v for k,v in fields.items()) and lo['width']==now['width'] and \
                lo['noise_kev']==now['noise_kev'] and escape_key(lo['strip_escape'])==escape_key(now['strip_escape']):
            return
        p=copy.deepcopy(self.mcaPreset)
        terms=p['sum']['terms']
        p['sum']=mcapresets.from_legacy(self.mcaFitOptionsDict(),now)['sum']     # now: a restored override too
        if fields['background']==in_force['background'] and fields['terms']==in_force['terms']:
            p['sum']['terms']=terms         # the terms in force are the preset's: its own list kept as it was
        self.mcaPreset=p

    PILEUP_KEYS=('pileup','pileup_tau_us','pileup_sigma_tau_us')   #: mca_line_options' pile-up settings (#421)

    def mcaPresetChecks(self):
        """(Fit check partner in eV, Merge window as a share of the Qz grid step): the preset's Checks and output rows
        ``checks.partner_ev`` and ``checks.merge_fraction`` (#738's manual, fix round), 300 and 0.1 by default."""
        c=(getattr(self,'mcaPreset',None) or {}).get('checks') or {}
        return float(c.get('partner_ev',300.0)),float(c.get('merge_fraction',fluorescence.MATCH_FRACTION))

    def mcaCheckPartnerFromPreset(self):
        """The Fit check's partner box takes the preset's Fit check partner (#738's manual, fix round), but only where
        that value itself changed since the box last took it: another preset with another partner, or the row edited.
        Any other edit, or a workbook's preset restored with the same partner, leaves the box alone: a value typed in it
        stays the user's for the session (the review's M1). The Fit check is drawn again where the box moved."""
        want=self.mcaPresetChecks()[0]
        if want==getattr(self,'mcaCheckPartnerApplied',None):
            return
        boxes=[e['half'] for e in getattr(self,'mcaCheckPages',None) or [] if e.get('half') is not None]
        if not boxes:               # the Fit check is not built yet: it is built at the preset's value
            return
        self.mcaCheckPartnerApplied=want
        moved=False
        for half in boxes:
            if half.value()!=want:
                half.setValue(want)
                moved=True
        if moved:
            self.mcaCheckChanged()

    @staticmethod
    def mcaMergeWindowDefault(rows,x,frac):
        """The Merge window proposed for ``rows`` on the axis ``x``: ``frac`` x the Qz grid step on the Qz axis, 0 on
        the others. At the default share (fluorescence.MATCH_FRACTION) it is fluorescence.default_merge_window's, to
        the bit."""
        if rows is None or not len(rows):
            return 0.0
        if frac==fluorescence.MATCH_FRACTION:
            return fluorescence.default_merge_window(rows,x)
        if x!='qz':
            return 0.0
        step=fluorescence.grid_step([r[1] for r in rows])
        return frac*step if step else 0.0

    def mcaPresetApply(self,preset,base=None,store=None,this_fit=None,noise_set=None,persist=True):
        """Take ``preset`` (and its ``base``; the user presets ``store``; the range and centres ``this_fit``, keV,
        else the present ones): the FitOptions and the preferences mca_fit, mca_line_options and mca_preset follow,
        and the Fit setup sub-tab shows it. Every part is fitted as asked (mcapresets.to_legacy,
        fitcore.presets.to_options), the sum's terms too (``FitOptions.terms``); only the rate blur is fitted without
        (no input count rates reach the per-element fit from the window yet), and said. It never fits. The detector
        noise and its set flag are the window's: a preset never changes them (only a noise typed in the sub-tab does,
        with ``noise_set`` True). ``persist`` False (a workbook's preset restored) writes no preference: the window's
        attributes only, the line width and escape held in ``mcaLineOverride``."""
        p,words=mcapresets.validate(preset)
        if noise_set is None:                  # the detector's noise is the detector's, not the preset's
            p['sum']['noise_kev']=float(self.mcaLineOptions()['noise_kev'])
            noise_set=self.mcaNoiseSet()
        else:
            noise_set=bool(noise_set)
        self.mcaPreset=p
        self.mcaCheckPartnerFromPreset()       # #738: Checks and output's Fit check partner sets the Fit check's box
        if base is not None:
            self.mcaPresetBase=tuple(base)
        if store is not None and persist:
            self.setPreference('mca_presets',store)
        fields,lo,_,_=mcapresets.to_legacy(p)
        o=self.mcaFitOptions
        xr,cs=this_fit if this_fit is not None else (o.x_range,o.centres)
        self.mcaFitOptions=dataclasses.replace(o,x_range=xr,centres=tuple(cs),**fields)
        if persist:
            self.mcaLineOverride=None
            self.setPreference('mca_fit',self.mcaFitOptionsDict())         # keV, and said so (2026-12-08)
            old=self.prefs.get('mca_line_options') or {}        # #421: the pile-up settings are the detector's, kept
            self.setPreference('mca_line_options',dict(lo,noise_set=noise_set,
                                                       **{k:old[k] for k in self.PILEUP_KEYS if k in old}))
            self.setPreference('mca_preset',copy.deepcopy(p))
        else:
            self.mcaLineOverride={'width':lo['width'],'strip_escape':lo['strip_escape']}
        for text in words:
            self.notify('Fit options: %s.' % text,title='Fit options',level='info')
        self.mcaFitSetupRefresh()

    def mcaPresetSettings(self):
        """The workbook's 'mca_preset' section (#636): the preset on show in full, as JSON."""
        return {'json':mcapresets.to_json(self.mcaPreset)}

    def mcaPresetRestore(self,text):
        """A workbook's preset (its JSON text): the window takes it, whatever the library holds now. Its base is the
        built-in or the user's preset of that name where there is one, else the start preset, shown as modified.
        False when the text is not a preset."""
        try:
            p=mcapresets.from_json(text) if isinstance(text,str) else mcapresets.validate(text)[0]
        except (TypeError,ValueError,AttributeError):
            return False
        m=p['meta']
        store=self.prefs.get('mca_presets') or {}
        if m.get('kind')=='user' and m.get('name') in store:
            base=('user',m['name'])
        elif m.get('kind')=='built-in' and mcapresets.built_in(m.get('id') or ''):
            base=('built-in',m['id'])
        else:
            base=('built-in',mcapresets.start_id())
        self.mcaPresetApply(p,base=base,persist=False)      # the window's, not the preferences' (as mca_fit was)
        return True

    def mcaPresetExtra(self):
        """The per-element fit's options from the preset (fitlines.plan's elements_extra): ``{'preset': the validated
        preset}``, which mcaelements_fit.fit_elements turns into ElementsOptions with fitcore.presets.to_options."""
        return mcapresets.to_legacy(self.mcaPreset)[2]

    # the preferences the Fit setup sub-tab shows and writes (#738 Task 5a); a change of one, from anywhere, shows
    # in the sub-tab (prefsdialog.set_preference)
    MCA_FIT_SETUP_KEYS=('mca_preset','mca_presets','mca_fit','mca_line_options','mca_elements','mca_fit_data_weights',
                        'mca_fit_recommended','mca_pymca_beside','mca_pymca_each','mca_fit_legacy','mca_channels',
                        'monitor_doubt_mca')
    MCA_STRIP_ROWS=('elements','normalise','calibration','monitor_rule')

    def setupMcaFitSetup(self,tabs):
        """#738 (the owner's spec of 2026-12-17: "the panel has become large enough to be a tab"): the Fit setup
        sub-tab (views/fitsetup.py), inserted after Spectra. It shows the window's settings as one preset
        (mcaFitSetupPreset) and writes every edit through to them (mcaFitSetupChanged); its Fit lines button is the
        MCA tab's. Since #738 Task 5b it is the one home of the MCA fit options (the docked panel is gone): its Save
        to workbook is the MCA tab's Save, its words go to the Messages pane, and it shows the settings again each
        time it is brought forward (a script may have set them)."""
        from views.fitsetup import FitSetupTab
        store={k:v for k,v in (self.prefs.get('mca_presets') or {}).items() if isinstance(v,dict)}
        tab=FitSetupTab(None,store=store)
        tab.settingsChanged.connect(self.mcaFitSetupChanged)
        tab.userPresetsChanged.connect(self.mcaFitSetupStore)
        tab.defaultElementsChosen.connect(self.mcaDefaultElementsChosen)
        tab.fitLinesButton.clicked.connect(self.mcaFitAction)
        tab.saveWorkbookButton.clicked.connect(lambda _c=False:self.saveMcaToWorkbook())
        tab.set_notify(lambda text:self.notify(text,title='Fit setup',level='info'))
        tabs.insertTab(1,tab,'Fit setup')
        addendumtip.tab_tip(tabs,tab,'Every choice of the MCA fit, from a preset.','mca.fit-setup')
        # #738 Task 7a: the previews fit the series in the background, never waited for (the review's fix round: no
        # nested runInBackground), and only while the sub-tab is on show
        tab.previews.set_lazy(True)
        tabs.currentChanged.connect(lambda i:self.mcaFitSetupRefresh() if tabs.widget(i) is tab else None)
        self.mcaFitSetup=tab
        strip=getattr(self,'mcaDataStrip',None)
        if strip is not None:
            strip.changed.connect(self.mcaFitSetupRefresh)
        self.mcaFitSetupRefresh()

    def mcaPreviewsData(self):
        """#738 Task 7a: the Fit setup previews are to show the spectra selected now (made when the previews need them,
        mcaPreviewSeries), or say "select a scan"."""
        prev=getattr(getattr(self,'mcaFitSetup',None),'previews',None)
        if prev is None:
            return
        nums=[n for n in (getattr(self,'selectedMcaScanNums',None) or []) if n in (getattr(self,'nomMcaData',None) or {})]
        # a replot of the same scans (a live update, an absorber change) keeps the points the user chose
        prev.set_series((lambda nums=nums:self.mcaPreviewSeries(nums)) if nums else None,
                        selection=(getattr(self,'specFileName',None),tuple(nums)))

    def mcaPreviewSeries(self,nums):
        """The spectra ``nums`` as the Fit setup previews show them (lss_core.fitpreview.Series, #738 Task 7a): in keV,
        as Fit lines fits them (all of them: the monitor rule is applied by Fit lines, whose own spectra the previews
        take after it runs); the type of experiment and each point's sum over the window for the default points; Fit
        lines' plan under the window's settings (the sub-tab writes through to them); the per-element spectra and
        options, made when the Element choice needs them. None where a spectrum is gone."""
        from lss_core import fitpreview
        try:
            data=[self.mcaKeV(n) for n in nums]
            pars=[self.mcaPar[n] for n in nums]
        except (KeyError,TypeError):
            return None
        if not data:
            return None
        kind,edge,xs,xname,window=self.mcaPreviewKind(pars)
        sof=getattr(self,'mcaScanOf',{}) or {}
        strip=getattr(self,'mcaDataStrip',None)
        extra=(getattr(self,'specFileName',''),tuple(nums),strip.values() if strip is not None else None)
        def off():                      # asked at each pass: ticking the per-element fits shows at once
            if not self.prefs.get('mca_elements',False):
                return 'the per-element fits are off (Checks and output)'
            return 'this file has no per-element spectra' if self.mcaElementsPlan(nums) is None else ''

        def load_elements():
            eplan=self.mcaElementsPlan(nums)
            if eplan is None:
                return None
            spectra=self.mcaElementsSeries(nums,*eplan)
            if not spectra:
                return None
            dt=fitlines.elements_dt_factors(eplan[0],sorted(spectra))
            eb=fitlines.elements_beams(eplan[0],self.mcaWavelengths(nums))
            return spectra,(lambda plan:fitlines.elements_options(plan,dt,eb))
        return fitpreview.Series(data,kind=kind,levels=fitpreview.levels_of(data,window),edge_index=edge,xs=xs,
                                 x_name=xname,names=[sof.get(n) for n in nums],
                                 ids=[(getattr(self,'specFileName',None),n) for n in nums],
                                 data_id=fitpreview.data_id_of(data,extra),
                                 plan_for=lambda _preset:self.mcaLinesPlan(nums,data),
                                 load_elements=load_elements,elements_off=off)

    def mcaPreviewKind(self,pars):
        """(kind, edge_index, xs, x_name, window) of spectra with the header parameters ``pars``, for the default points
        (lss_core.fitpreview.kind_of; #738 Task 7a, factored out for 7b): the window is the fit's range, else the Sum
        All field's (keV); the line's centre, else the window's middle; the Qc the Fit check marks."""
        from lss_core import fitpreview,mcaelements_fit
        o=self.mcaFitOptions
        window=o.x_range
        if window is None:
            try:
                k=self.mcaTabScale()
                window=tuple(sorted(float(t)/k for t in str(self.ui.mcaRanLineEdit.text()).split(':')))
                window=window if len(window)==2 else None
            except ValueError:
                window=None
        beams=fitlines.pars_beams(pars)
        centre=mcaelements_fit.centre_of(o)
        if centre is None and window is not None:
            centre=0.5*(window[0]+window[1])
        try:
            qc=float(self.ui.refQcLineEdit.text())     # the Qc the Fit check marks: the XFNTR's "near Qc" point
        except (AttributeError,ValueError):
            qc=None
        return fitpreview.kind_of(pars,beams,centre,window,qc=qc)+(window,)

    def mcaFitSetupStore(self,store):
        """The Fit setup sub-tab saved, renamed or deleted a preset of the user's: the store is kept (the preference
        mca_presets) and the window takes the tab's preset with its new base, so that a preset saved is the window's
        base at once, as the Fit options panel's Save made it (#636)."""
        self.mcaFitSetupWriting=True
        try:
            self.setPreference('mca_presets',dict(store))
        finally:
            self.mcaFitSetupWriting=False
        self.mcaFitSetupChanged()

    def mcaFitSetupPileupRefresh(self):
        """#421 in the Fit setup sub-tab: whether the next Fit lines corrects the files in hand, and the scan's own tau
        while the correction is on (the Fit options panel's pile-up row showed both)."""
        tab=getattr(self,'mcaFitSetup',None)
        if tab is None or not hasattr(self,'prefs'):
            return
        try:
            wanted=bool(self.mcaPileupState()['wanted'])
        except (AttributeError,KeyError,TypeError,ValueError):
            wanted=None                 # the window still being built: nothing read yet
        tab.set_pileup(wanted,self.mcaScanTauNow() if wanted else None)

    def mcaFitSetupFacts(self):
        """What the Fit setup sub-tab's filed rows show on "from file" (pinned.FileFacts.suggested), with the Data
        strip's facts: the range and the centres the window uses now, keV (its FitOptions, else the Range field's
        window), as the Fit options panel's "This fit" showed them (#636; keV now, as the rows say)."""
        from lss_core.fitcore import pinned
        o=self.mcaFitOptions
        rng=list(o.x_range) if o.x_range is not None else None
        if rng is None:
            try:
                k=self.mcaTabScale()
                rng=sorted(float(t)/k for t in str(self.ui.mcaRanLineEdit.text()).split(':'))
                rng=rng if len(rng)==2 and all(np.isfinite(rng)) else None
            except ValueError:
                rng=None
        cen=', '.join('%g' % c for c in o.centres) if o.centres else None
        strip=getattr(self,'mcaDataStrip',None)
        facts=strip.facts if strip is not None and strip.facts is not None else pinned.FileFacts()
        return facts._replace(suggested=dict(facts.suggested or {},**{'window.range_kev':rng,'peaks.centres_kev':cen}))

    def mcaPresetBasePreset(self):
        """The preset the window's is compared with: its base (mcaPresetBase), the built-in or the user's preset of
        that name; the start preset where that is gone."""
        kind,name=tuple(getattr(self,'mcaPresetBase',None) or ('built-in',mcapresets.start_id()))
        store=self.prefs.get('mca_presets') or {}
        if kind=='user' and isinstance(store.get(name),dict):
            p=mcapresets.validate(store[name])[0]
            p['meta'].update(name=name,kind='user')
            return p
        return mcapresets.built_in(name if kind=='built-in' and mcapresets.built_in(name or '') else
                                   mcapresets.start_id())

    def mcaFitSetupPreset(self):
        """The window's MCA fit settings as one preset: the preset in force (mcaPreset, following options set
        elsewhere), with the rows the window keeps in preferences of their own (data weights, the recommender, the
        per-element fits, PyMca beside, the legacy dialog, the pile-up correction) and the Data strip's as they are."""
        fp=mcapresets.source()
        self.mcaPresetSync()
        p=copy.deepcopy(self.mcaPreset)
        pr=self.prefs
        fp.set_path(p,'statistics.weights','data' if pr.get('mca_fit_data_weights',False) else 'poisson')
        fp.set_path(p,'statistics.recommend',bool(pr.get('mca_fit_recommended',False)))
        fp.set_path(p,'checks.elements',bool(pr.get('mca_elements',False)))
        fp.set_path(p,'beside.pymca',('each' if pr.get('mca_pymca_each',False) else 'series')
                    if pr.get('mca_pymca_beside',False) else 'off')
        fp.set_path(p,'code.legacy_dialog',bool(pr.get('mca_fit_legacy',False)))
        lo=self.mcaLineOptions()
        fp.set_path(p,'corrections.pileup',{'auto':'auto',True:'on',False:'off'}.get(fitlines.pileup_mode(lo),'auto'))
        fp.set_path(p,'corrections.tau_us',float(lo.get('pileup_tau_us') or 0.0))
        fp.set_path(p,'corrections.sigma_tau_us',float(lo.get('pileup_sigma_tau_us') or 0.0))
        strip=getattr(self,'mcaDataStrip',None)
        if strip is not None:
            vals=strip.values()
            for k in self.MCA_STRIP_ROWS:
                fp.set_path(p,'strip.'+k,vals[k])
        return mcapresets.validate(p)[0]

    def mcaFitSetupRefresh(self,*_):
        """The Fit setup sub-tab shows the window's settings now (not while it writes them itself). The base it
        compares with carries the window's detector noise and pile-up correction: they are the detector's, not the
        method's, so they alone never make a preset Custom (the Fit options panel's rule, #636 and #421)."""
        tab=getattr(self,'mcaFitSetup',None)
        if tab is None or getattr(self,'mcaFitSetupWriting',False) or not hasattr(self,'mcaPreset'):
            return                     # before the window's preset is made (mcaPresetInitial), nothing to show
        store={k:v for k,v in (self.prefs.get('mca_presets') or {}).items() if isinstance(v,dict)}
        tab.set_user_presets(store)
        now=self.mcaFitSetupPreset()
        base=self.mcaPresetBasePreset()
        base['sum']['noise_kev']=now['sum']['noise_kev']
        base['corrections']=copy.deepcopy(now['corrections'])
        tab.show(now,base)
        tab.set_default_elements(self.mcaChannelsPreference())     # m01 a2: no row of the preset, shown beside it
        tab.set_file_facts(self.mcaFitSetupFacts())
        tab.set_result(self.mcaFitSummary() if hasattr(self,'mcaLineFits') else None)
        self.mcaFitSetupPileupRefresh()

    def mcaFitSetupChanged(self):
        """A row of the Fit setup sub-tab changed, or a preset was chosen there: the window takes it. The rows the
        window keeps in preferences of their own are written first, then the Data strip's rows go to the strip, then
        the preset goes through mcaPresetApply (mca_preset, mca_fit, mca_line_options), as the Fit options panel's
        edits do. A detector noise typed in the sub-tab is kept as set (the panel's rule)."""
        tab=getattr(self,'mcaFitSetup',None)
        if tab is None:
            return
        fp=mcapresets.source()
        p=tab.preset()
        leaf=lambda path:fp._leaf(p,path)
        b=tab.base()['meta']
        base=('user',b['name']) if b.get('kind')=='user' else ('built-in',b.get('id') or mcapresets.start_id())
        self.mcaFitSetupWriting=True
        try:
            self.setPreference('mca_fit_data_weights',leaf('statistics.weights')=='data')
            self.setPreference('mca_fit_recommended',bool(leaf('statistics.recommend')))
            beside=leaf('beside.pymca')
            self.setPreference('mca_pymca_beside',beside!='off')
            if beside!='off':
                self.setPreference('mca_pymca_each',beside=='each')
            self.setPreference('mca_fit_legacy',bool(leaf('code.legacy_dialog')))
            if tab.lastEdited() is not None:    # #421: the pile-up is the detector's; a preset chosen keeps it
                mode={'auto':'auto','on':True,'off':False}[leaf('corrections.pileup')]
                self.mcaSetPileup(mode=mode,tau=leaf('corrections.tau_us'),sigma=leaf('corrections.sigma_tau_us'))
            self.setPreference('mca_elements',bool(leaf('checks.elements')))
            strip=getattr(self,'mcaDataStrip',None)
            if strip is not None:
                try:
                    strip.set_values({k:leaf('strip.'+k) for k in self.MCA_STRIP_ROWS})
                except ValueError as e:
                    self.notify('Fit setup: the Data strip kept its values (%s).' % e,title='Fit setup',level='info')
            # the noise is set only where its own row was edited: a preset chosen keeps the detector's (#636)
            noise=float(self.mcaLineOptions()['noise_kev'])
            typed=tab.lastEdited()=='sum.noise_kev' and abs(float(leaf('sum.noise_kev'))-noise)>1e-12
            # the range and centres from the preset as validate() leaves it, which mcaPresetApply takes: a pinned value
            # it refuses (a range from 0 keV) is the file's in the fit too, as the preset and the Messages pane say
            self.mcaPresetApply(p,base=base,noise_set=True if typed else None,
                                this_fit=self.mcaFitSetupThisFit(mcapresets.validate(p)[0]))
        finally:
            self.mcaFitSetupWriting=False
        self.mcaFitSetupRefresh()

    def mcaFitSetupThisFit(self,p):
        """(x_range, centres), keV, for the window's FitOptions from the preset ``p`` the Fit setup sub-tab shows
        (validated): the Fit options panel's "This fit" (#636) is the filed rows window.range_kev and peaks.centres_kev
        now. A row pinned gives its value; pinned to text that is not numbers, the window's own (the Range field; the
        line's centres, found by the fit), as the per-element fit then takes the file's, said once in the Messages
        pane. A row from file gives the window's own where what is in force was pinned: the preset in force says so,
        or the window still fits the value this sub-tab last pinned; else it keeps what the window has (a restored
        workbook's, a script's)."""
        from lss_core.fitcore import pinned
        fp=mcapresets.source()
        o=self.mcaFitOptions
        out=[o.x_range,tuple(o.centres)]
        put=getattr(self,'mcaFitSetupPinned',None) or {}
        for k,(path,own) in enumerate((('window.range_kev',None),('peaks.centres_kev',()))):
            v,was=fp._leaf(p,path),fp._leaf(self.mcaPreset,path)
            if pinned.mode(v)=='pinned':
                words=[]
                got=fp.numbers(pinned.value_of(v),path,words,count=2 if k==0 else None)
                if got is None:
                    out[k]=own
                    if v!=was:
                        for text in words:
                            self.notify('Fit options: %s.' % text,title='Fit options',level='info')
                else:
                    out[k]=tuple(sorted(got)) if k==0 else tuple(got)
            elif pinned.mode(was)=='pinned' or (path in put and out[k]==put[path]):
                out[k]=own
            put[path]=out[k] if pinned.mode(v)=='pinned' else None
        self.mcaFitSetupPinned=put
        return tuple(out)

    def showCutsPage(self):
        """The Line/Area Cuts page in front, as a cut drawn puts it (#884: while the Experiment layout borrows the
        page, its GID › Map & cuts (classic) shows its Cuts sub-tab instead, on cutsPageShown)."""
        self.ui.PlotWidget.setCurrentWidget(self.ui.cutAreaTab)
        self.cutsPageShown.emit()

    def updateCutPlotData(self):
        if self.det!='Pilatus':   # no cut plotted: display options do nothing
            return
        self.showCutsPage()
        self.cutLogX=self.ui.cutLogXCheckBox.checkState()
        self.cutLogY=self.ui.cutLogYCheckBox.checkState()
        self.cutGrid=self.ui.cutGridCheckBox.checkState()
        self.ui.cutPlotMplWidget.canvas.ax.set_xscale('linear')
        self.ui.cutPlotMplWidget.canvas.ax.set_yscale('linear')
        self.ui.cutPlotMplWidget.canvas.ax.set_ylabel('Intensity (counts / %s)' % self.pilPer())   # #433
        self.ui.cutPlotMplWidget.canvas.ax.grid(visible=False)
        # the SPEC file's name, not its whole path (a long, private path on the figure; #884)
        title='File: '+os.path.basename(str(self.specFileName))+' S# '+listText(np.sort(self.selectedScanNums))
        if self.det=='Pilatus':
            currentcutindex=self.ui.pilCutDirComboBox.currentIndex()
            cutrange=str(self.ui.pilIntRangeLineEdit.text())
        if currentcutindex==2:
            self.ui.cutPlotMplWidget.canvas.ax.set_title(title+'\n'+'H Cut     Vint Range['+cutrange+']', fontsize=16)
        elif currentcutindex==3:
            self.ui.cutPlotMplWidget.canvas.ax.set_title(title+'\n'+'V Cut     Hint Range['+cutrange+']', fontsize=16)
        elif currentcutindex==0:
            self.ui.cutPlotMplWidget.canvas.ax.set_title(title+'\n'+'Q H Cut     Qz Range['+cutrange+']', fontsize=16)
        else:
            self.ui.cutPlotMplWidget.canvas.ax.set_title(title+'\n'+'Q V Cut     Qxy Range['+cutrange+']', fontsize=16)
        if self.pilGIDshow==0 and self.pilGISAXSshow==0:   # F97: the axis the cut was made on (lss_core.cuts.axis_label)
            self.ui.cutPlotMplWidget.canvas.ax.set_xlabel(self.cutXLabel(currentcutindex), fontsize=16)
        else:                                             # a cut of the GID or GISAXS map: Qxy or Qz, as before
            self.ui.cutPlotMplWidget.canvas.ax.set_xlabel(r'$Q_{xy}$'+' '+r'$[\AA^{-1}]$' if currentcutindex==0 else
                                                          r'$Q_z$'+' '+r'$[\AA^{-1}]$', fontsize=16)
        ax=self.ui.cutPlotMplWidget.canvas.ax

        def positive(get):          # a log axis needs a value above 0 to draw: matplotlib raised on all-zero cuts
            return any(np.any(np.asarray(get(l),dtype=float)>0) for l in ax.lines)
        for on,name,get,scale in ((self.cutLogX,'x',lambda l:l.get_xdata(),ax.set_xscale),
                                  (self.cutLogY,'y',lambda l:l.get_ydata(),ax.set_yscale)):
            if on==0:
                continue
            if positive(get):
                scale('log')
            elif getattr(self,'cutLogNoticed',None)!=(name,tuple(id(l) for l in ax.lines)):
                self.cutLogNoticed=(name,tuple(id(l) for l in ax.lines))     # once per cut drawn, not per redraw
                self.notify('The cut has no %s value above 0: its %s axis stays linear.'%(name,name),
                            title='Line/Area Cuts',level='info')
        if self.cutGrid!=0:
            self.ui.cutPlotMplWidget.canvas.ax.grid(visible=True,color='r',linestyle='--')
        if self.ui.cutLegendCheckBox.checkState()!=0:
            V.legend(self.ui.cutPlotMplWidget.canvas.ax,loc=self.ui.cutLegendLocComboBox.currentIndex()+1)
        self.ui.cutPlotMplWidget.canvas.draw()
        
    def cutExportProblem(self):
        """Why the cuts' Export cannot write them now ('' when it can)."""
        cut=getattr(self,'cutData',None)         # a dict of cuts, or one cut's array (a GID or GISAXS map's)
        if self.det!='Pilatus' or cut is None or len(cut)==0:
            return 'There is no cut to save yet, please make a cut first!'
        if isinstance(self.cutData,dict):   # per-frame or summed cuts: they must match the present selection
            summed=self.ui.gixSumCheckBox.checkState()!=0
            frames=self.selectedPilFramesNums
            if (summed and -1 not in self.cutData) or (not summed and any(i not in self.cutData for i in frames)) or (not summed and len(frames)==0):
                return ('The frame selection or the "Sum" option changed after the cut was made. Please make the cut '
                        'again before saving.')
        return ''

    def saveCutData(self):
        problem=self.cutExportProblem()
        if problem:
            self.messageBox(problem)
            return
        name=QFileDialog.getSaveFileName(caption='Export cuts (the name gets <frame>_cut.txt or _sumcut.txt)',
                                         directory=self.directory)[0]
        if name=='':   # dialog cancelled
            return
        self.saveCutDataTo(name)

    def saveCutDataTo(self,name):
        """The cuts' Export, its file name given (#884: the old button asks for it, the Experiment layout's
        File › Export… gives it): written, said, and the script's line. Returns the paths written; ValueError when
        there is no cut to write (cutExportProblem)."""
        problem=self.cutExportProblem()
        if problem:
            raise ValueError(problem)
        self.saveFileName=str(name)
        typed=self.saveFileName              # a cut on a GID or GISAXS map is written to this name as it is
        self.saveFileName=self.exportStem(self.saveFileName,('_sumcut.txt','_cut.txt'))
        if self.det=='Pilatus':
            if self.pilGIDshow==0 and self.pilGISAXSshow==0:
                if self.ui.gixSumCheckBox.checkState()!=0:
                    names=[(self.saveFileName+itemLabels(self.ui.imageListWidget.item(0))[0]+'_sumcut.txt',-1)]
                else:
                    names=[(self.saveFileName+'_'.join(itemLabels(self.ui.imageListWidget.item(i)))+'_cut.txt',i)
                           for i in self.selectedPilFramesNums]
                existed=self.existingFiles([n for n,_ in names])
                for self.fname,i in names:
                    np.savetxt(self.fname,self.cutData[i],fmt='%.4f\t%.4e\t%.4e')
                self.exportNotice([n for n,_ in names],existed)
                self.scriptLine(self.cutScript(self.saveFileName))
                return [n for n,_ in names]
            else:
                self.fname=typed
                existed=self.existingFiles([typed])
                np.savetxt(self.fname,self.cutData,fmt='%.4f\t%.4e\t%.4e')
                self.exportNotice([typed],existed)
                return [typed]
        return []
        
            
            
    def displayScanInfo(self):
        Dialog=QDialog(self)
        ui=uic.loadUi(resource('scanInfoDialog.ui'),Dialog)
        ui.show()
        snumtit=''
        impsnumtit=''
        for i in self.selectedScanNums:
            try:
                for j in range(self.specRead.Data[i]['StartScanLineNum'],self.specRead.Data[i+1]['StartScanLineNum']):
                    snumtit=snumtit+self.specRead.SpecFileFull[j]
            except:
                for j in range(self.specRead.Data[i]['StartScanLineNum'],len(self.specRead.SpecFileFull)):
                    snumtit=snumtit+self.specRead.SpecFileFull[j]
            try:
                impsnumtit=impsnumtit+self.specData[i]['ScanLine']+'\n'
                impsnumtit=impsnumtit+'Detector:\t'+self.specPar[i]['Detector']+'\n\n'
                impsnumtit=impsnumtit+'Energy:\t'+str(format(12.39842/self.specPar[i]['Wavelength'],'.4f'))+' keV\n\n'
                impsnumtit=impsnumtit+'Wavelength:\t'+str(self.specPar[i]['Wavelength'])+' '+u'\u212b'+'\n\n'  
                impsnumtit=impsnumtit+'Absorber\t'+('unknown' if self.specPar[i].get('Absorber') is None else str(self.specPar[i]['Absorber']))+'\n\n'
                impsnumtit=impsnumtit+'SX\t'+str(self.specPar[i]['Sample_X'])+'\n\n'
                impsnumtit=impsnumtit+'Qx\tQy\tQz\n'
                impsnumtit=impsnumtit+str(self.specPar[i]['Q'][0])+'\t'+str(self.specPar[i]['Q'][1])+'\t'+str(self.specPar[i]['Q'][2])+'\n\n'
                impsnumtit=impsnumtit+'S1 [H, V]\tS4 [H, V]\tS5 [H]\n'
                impsnumtit=impsnumtit+'['+str(format(self.specPar[i]['S1L']+self.specPar[i]['S1R'],'.3f'))+', '+str(format(self.specPar[i]['S1T']+self.specPar[i]['S1B'],'.3f'))+']\t'+'['+str(format(self.specPar[i]['S4L']+self.specPar[i]['S4R'],'.1f'))+', '+str(format(self.specPar[i]['S4T']+self.specPar[i]['S4B'],'.1f'))+']\t'+'['+str(format(self.specPar[i]['S5L']+self.specPar[i]['S5R'],'.1f'))+']\n\n'
                impsnumtit=impsnumtit+'S2 [H, V]\tS3 [H, V]\tS7 [H, V]\n'
                impsnumtit=impsnumtit+'['+str(format(self.specPar[i]['S2L']+self.specPar[i]['S2R'],'.1f'))+', '+str(format(self.specPar[i]['S2T']+self.specPar[i]['S2B'],'.1f'))+']\t'+'['+str(format(self.specPar[i]['S3L']+self.specPar[i]['S3R'],'.1f'))+', '+str(format(self.specPar[i]['S3T']+self.specPar[i]['S3B'],'.1f'))+']\t'+'['+str(format(self.specPar[i]['S7L']+self.specPar[i]['S7R'],'.1f')+', '+str(format(self.specPar[i]['S7T']+self.specPar[i]['S7B'],'.1f')))+']\n\n'
                if self.specPar[i]['Detector']=='Pilatus':
                    impsnumtit=impsnumtit+'pd[x, y]:\t['+str(self.specPar[i]['DBPos'][0])+', '+str(self.specPar[i]['DBPos'][1])+']\n'
                impsnumtit=impsnumtit+'-----------------------------------------------\n'
            except:
                impsnumtit='No detailed info found in SPEC file!!!'
        ui.scanInfoTextBrowser.append(snumtit)
        ui.impInfoTextBrowser.append(impsnumtit)
        
        Dialog.exec_()  
        
            
        
    def calg_l2(self):
        if not self.calScansReady():
            return
        Dialog=QDialog(self)
        self.uig_l2=uic.loadUi(resource('g_l2Dialog.ui'), Dialog)
        self.uig_l2.show()
        scannum=list(self.selectedScanNums)   # scan numbers already (the list's text), not row indices
       # self.g_l2alpha=[self.specPar[i]['In_Rot'] for i in self.selectedScanNums]
        self.g_l2alpha = [alignment.incidence_deg(self.specPar[i]) for i in self.selectedScanNums]
        self.g_l2center=[self.scanCenter[i] for i in self.selectedScanNums]
        self.g_l2=[self.specPar[i]['g_l2'] for i in self.selectedScanNums]
        self.uig_l2.g_l2ScanLineEdit.setText(str(scannum)[1:-1])
        self.uig_l2.g_l2CenterLineEdit.setText(str(self.g_l2center)[1:-1])
        self.uig_l2.g_l2CalPushButton.clicked.connect(self.g_l2plot)
        Dialog.exec_()
        
    def g_l2plot(self):
        self.uig_l2.g_l2TextBrowser.clear()
        if len(self.g_l2alpha)<2:   # two unknowns (offset and length) need at least two scans
            self.messageBox('Please select at least two scans taken at different incident angles for this calibration.')
            return
        if self.uig_l2.g_l2centercheckBox.checkState()!=0:
            typed=self._typed_centres(self.uig_l2.g_l2CenterLineEdit.text(),len(self.g_l2alpha))
            if typed is None:
                return
            self.g_l2center=typed
        try:
            fit=alignment.fit_g_l2(self.g_l2alpha,self.g_l2center,self.g_l2)
        except ValueError:
            self.messageBox('Please select at least two scans taken at different incident angles for this calibration.')
            return
        fp=[fit.offset,fit.length]
        self._gl_plot(self.uig_l2.g_l2plotWidget.canvas,self.g_l2alpha,self.g_l2center,fp,'g_l2= %.3f'%fp[1],'Sh_Center [mm]')
        # the lines are lss_core.alignment's (one copy with the experiment layout); '' is the dialog's blank line
        for line in alignment.geometry_lines(fit,[i+1 for i in self.selectedScanNums],self.g_l2):
            self.uig_l2.g_l2TextBrowser.append(line or '\n')

    def _typed_centres(self,text,n):   # the g_l dialogs' "use typed centres": one number per scan, or a message and None
        try:
            centres=list(map(float, str(text).split(',')))
        except ValueError:
            self.messageBox('The typed centres could not be read: type one number per selected scan, separated by commas.')
            return None
        if len(centres)!=n:
            self.messageBox('Please type one centre per selected scan: %d typed for %d scan%s.'%(len(centres),n,'' if n==1 else 's'))
            return None
        return centres
        
    def calg_l3(self):
        if not self.calScansReady():
            return
        Dialog=QDialog(self)
        self.uig_l3=uic.loadUi(resource('g_l3Dialog.ui'), Dialog)
        self.uig_l3.show()
        scannum=list(self.selectedScanNums)   # scan numbers already (the list's text), not row indices
        #self.g_l3alpha=[self.specPar[i]['In_Rot'] for i in self.selectedScanNums]
        self.g_l3alpha = [alignment.incidence_deg(self.specPar[i]) for i in self.selectedScanNums]
        self.g_l3center=[self.scanCenter[i] for i in self.selectedScanNums]
        self.g_l3=[self.specPar[i]['g_l3'] for i in self.selectedScanNums]
        self.g_l2=[self.specPar[i]['g_l2'] for i in self.selectedScanNums]
        self.uig_l3.g_l3ScanLineEdit.setText(str(scannum)[1:-1])
        self.uig_l3.g_l3CenterLineEdit.setText(str(self.g_l3center)[1:-1])
        self.uig_l3.g_l3CalPushButton.clicked.connect(self.g_l3plot)
        Dialog.exec_()
        
    def _gl_plot(self,canvas,alpha,centre,fp,label,ylabel):   # g_l2 and g_l3: the centres (red) and the fitted sine (blue), through views.plot
        ax=canvas.ax
        ax.clear()
        alpha=np.array(alpha)
        V.points(ax,alpha,centre,colour_='r')
        V.fit_line(ax,alpha,fp[0]-fp[1]*np.sin(alpha*np.pi/180),colour_='b',ls='-',label=label)
        ax.set_xlabel('Alpha [Degrees]')
        ax.set_ylabel(ylabel)
        V.legend(ax)
        canvas.draw()

    def g_l3plot(self):
        self.uig_l3.g_l3TextBrowser.clear()
        if len(self.g_l3alpha)<2:   # two unknowns (offset and length) need at least two scans
            self.messageBox('Please select at least two scans taken at different incident angles for this calibration.')
            return
        if self.uig_l3.g_l3centercheckBox.checkState()!=0:
            typed=self._typed_centres(self.uig_l3.g_l3CenterLineEdit.text(),len(self.g_l3alpha))
            if typed is None:
                return
            self.g_l3center=typed
        try:
            fit=alignment.fit_g_l3(self.g_l3alpha,self.g_l3center,self.g_l2,self.g_l3)
        except ValueError:
            self.messageBox('Please select at least two scans taken at different incident angles for this calibration.')
            return
        fp=[fit.offset,fit.length]
        self._gl_plot(self.uig_l3.g_l3plotWidget.canvas,self.g_l3alpha,self.g_l3center,fp,'g_l2-g_l3= %.3f'%fp[1],'Oh_Center [mm]')
        # as g_l2plot: lss_core.alignment's lines ("new (g_l2-g_l3)", where it printed "g_l2_g_l3" until 2026-12-10)
        for line in alignment.geometry_lines(fit,[i+1 for i in self.selectedScanNums],self.g_l2,self.g_l3):
            self.uig_l3.g_l3TextBrowser.append(line or '\n')
    
    def calScansReady(self):   # the g_l calibrations need plotted scans with a fitted centre
        if len(self.selectedScanNums)==0:
            self.messageBox('Please select the scans first!')
            return False
        if any(i not in self.scanCenter for i in self.selectedScanNums):
            self.messageBox('Please plot the selected scans first, the scan centers come from the peak fit!')
            return False
        return True

    def calabsrat(self):
        if len(self.selectedScanNums)==0:
            self.messageBox('Please select an absorber scan first!')
            return
        scannum=self.selectedScanNums[0]
        if self.specData[scannum]['ScanVar'][0]!='Absorber':
            self.messageBox('Error:: This scan is NOT an absorber scan!!')
        else:
            Dialog=QDialog(self)
            uiabs=uic.loadUi(resource('absratioDialog.ui'), Dialog)
            uiabs.show()
            x=self.specData[scannum]['Absorber']
            z=self.specData[scannum]['Monc']
            fit=alignment.fit_absorber_ratio(x,self.specData[scannum][str(self.ui.spYComboBox.currentText())],z,self.specData[scannum]['Seconds'])
            y=fit.y
            fp=[fit.source,fit.ratio,fit.dead]
            uiabs.absRatplotWidget.canvas.ax.clear()
            V.points(uiabs.absRatplotWidget.canvas.ax,x,np.exp(y),colour_='r',log=True)
            V.fit_line(uiabs.absRatplotWidget.canvas.ax,x,fit.model(x),colour_='b',ls='-')   # the fitted model (#472)
            uiabs.absRatplotWidget.canvas.ax.set_xlabel('Absorber Number')
            uiabs.absRatplotWidget.canvas.ax.set_ylabel('Intensity')
            uiabs.absRatplotWidget.canvas.ax.set_yscale('log')
            uiabs.absRatplotWidget.canvas.draw()
            fields=alignment.absorber_fields(scannum+1,fit)   # one copy of the text with the experiment layout
            for edit,text in zip((uiabs.absRatScanLineEdit,uiabs.absRatAbsLineEdit,uiabs.absRatSouLineEdit,uiabs.absRatDeaLineEdit),fields):
                edit.setText(text)
            Dialog.exec_()
        
    def updatePlotFile(self): #update plot files in the listwidget
        self.ui.plotFileListWidget.clear()
        for i in range(len(self.plotfiles)):
            self.ui.plotFileListWidget.addItem('#'+str(i+1)+self.halftab+paths.short(self.plotfiles[i]))

    def addPlotFile(self): #add plot files into the listwidget and deselect all ref files in the listwidget
        f=QFileDialog.getOpenFileNames(caption='Select Multiple Files to import', directory=self.directory, filter='Files (*.*)')[0]
        self.plotfiles=self.plotfiles+list(map(str, f))
        self.updatePlotFile()
        
    def updateSelectedPlotFile(self): #update the selected ref files in the listwidget
        selectedplotfiles=self.ui.plotFileListWidget.selectedItems()
        self.fitplotstatus=0
        self.selectedplotfiles_rows=[]
        for item in selectedplotfiles:
            self.selectedplotfiles_rows.append(self.ui.plotFileListWidget.row(item))
        self.selectedplotfiles_rows.sort()
        self.plotscale=[[1,0,1,0] for i in range(len(self.selectedplotfiles_rows))]
        self.updatePlotPlot()
        
    def removePlotFile(self): #remove plot files in the listwidget and deselect all ref files in the listwidget
        items=self.ui.plotFileListWidget.selectedItems()
        items.reverse()
        for item in items:
            self.plotfiles.pop(self.ui.plotFileListWidget.row(item))
        self.ui.plotFileListWidget.clear()
        self.updatePlotFile()
                
        
    def upPlotFile(self):
        rows=self.selectedplotfiles_rows
        for i in rows:
            self.plotfiles.insert(max(0,i-1),self.plotfiles.pop(i))
        self.updatePlotFile()
        for i in rows:
            self.ui.plotFileListWidget.item(i-1).setSelected(True)#setItemSelected(self.ui.plotFileListWidget.item(i-1),True)
        
    def downPlotFile(self):
        rows=self.selectedplotfiles_rows
        rows.reverse()
        for i in self.selectedplotfiles_rows:
            self.plotfiles.insert(min(len(self.plotfiles),i+1),self.plotfiles.pop(i))   
        self.updatePlotFile()
        for i in rows:
            self.ui.plotFileListWidget.item(i+1).setSelected(True)#setItemSelected(self.ui.plotFileListWidget.item(i+1),True)
        
    def updatePlotPlot(self): #update the plot in the plot plotwidget
        self.ui.PlotMplWidget.canvas.ax.clear()
        labelsize=self.ui.onedLabelSizeSpinBox.value()
        ticksize=self.ui.onedTickSizeSpinBox.value()
        if self.ui.onedStyComboBox.currentIndex()==0:
            style='o'
        elif self.ui.onedStyComboBox.currentIndex()==1:
            style='-'
        elif self.ui.onedStyComboBox.currentIndex()==2:
            style='o-'
        marks,join='o' in style,'-' in style           # the toolkit's markers and joining line (views.plot)
        if  len(self.selectedplotfiles_rows)!=0: #plot plot files
            for i in range(len(self.selectedplotfiles_rows)):
                try:
                    data1=np.loadtxt(str(self.plotfiles[self.selectedplotfiles_rows[i]]), comments='#')
                except:
                    QMessageBox.warning(self, 'File Error','The data file doesnot seems to have column data only. Please check',QMessageBox.Ok)
                    return
                data1=data1[np.argsort(data1[:,0])]
                datalabel=paths.base(self.plotfiles[self.selectedplotfiles_rows[i]])
                try:
                    V.points(self.ui.PlotMplWidget.canvas.ax,data1[:,0]*self.plotscale[i][0]+self.plotscale[i][1],data1[:,1]*self.plotscale[i][2]+self.plotscale[i][3],data1[:,2]*self.plotscale[i][2],k=i,markers=marks,joined=join,log=self.ui.plotLogYCheckBox.checkState()!=0,label='#'+str(self.selectedplotfiles_rows[i]+1)+' '+datalabel)
                except:
                    V.points(self.ui.PlotMplWidget.canvas.ax,data1[:,0]*self.plotscale[i][0]+self.plotscale[i][1],data1[:,1]*self.plotscale[i][2]+self.plotscale[i][3],None,k=i,markers=False,joined=True,label='#'+str(self.selectedplotfiles_rows[i]+1)+' '+datalabel)
        if self.fitplotstatus!=0:  #add fit result
            fitdata=np.array(self.peakfitdata)
            fitbgdata=np.array(self.peakbgfitdata)
            V.fit_line(self.ui.PlotMplWidget.canvas.ax,fitdata[:,0],fitdata[:,1],colour_='r',ls='-',label=self.peakFitLabel())
            V.fit_line(self.ui.PlotMplWidget.canvas.ax,fitbgdata[:,0],fitbgdata[:,1],colour_='g',ls='-')
        self.drawPeakFitResiduals(self.ui.PlotMplWidget.canvas.ax,self.fitplotstatus!=0)   # F74
        if self.ui.plotLogXCheckBox.checkState()!=0:
            self.ui.PlotMplWidget.canvas.ax.set_xscale('log')
        if self.ui.plotLogYCheckBox.checkState()!=0:
            self.ui.PlotMplWidget.canvas.ax.set_yscale('log')
        if self.ui.plotGridCheckBox.checkState()!=0:
            self.ui.PlotMplWidget.canvas.ax.grid(visible=True,color='r',linestyle='--')
        if self.ui.plotLegendCheckBox.checkState()!=0:
            V.legend(self.ui.PlotMplWidget.canvas.ax,loc=self.ui.plotLegendLocComboBox.currentIndex()+1)
        self.ui.PlotMplWidget.canvas.ax.set_xlabel('X', fontsize=labelsize)
        self.ui.PlotMplWidget.canvas.ax.set_ylabel('Y', fontsize=labelsize)
        self.ui.PlotMplWidget.canvas.ax.tick_params(labelsize=ticksize)
        self.ui.PlotMplWidget.canvas.draw()
        
    def graPlotPlot(self): #deriative data wiht x-axis having equal spacing
        self.ui.PlotMplWidget.canvas.ax.clear()
        labelsize=self.ui.onedLabelSizeSpinBox.value()
        ticksize=self.ui.onedTickSizeSpinBox.value()
        if self.ui.onedStyComboBox.currentIndex()==0:
            style='o'
        elif self.ui.onedStyComboBox.currentIndex()==1:
            style='-'
        elif self.ui.onedStyComboBox.currentIndex()==2:
            style='o-'
        marks,join='o' in style,'-' in style           # the toolkit's markers and joining line (views.plot)
        if  len(self.selectedplotfiles_rows)!=0: #plot plot files
            for i in range(len(self.selectedplotfiles_rows)):
                data1=np.loadtxt(str(self.plotfiles[self.selectedplotfiles_rows[i]]), comments='#')
                data1=data1[np.argsort(data1[:,0])]
                x=np.linspace(data1[:,0][0],data1[:,0][-1],len(data1))
                fint=interp1d(data1[:,0], data1[:,1], kind='linear')
                y=fint(x)
                y=np.gradient(y)
                self.gradata=np.vstack((x,y)).T
                datalabel=paths.base(self.plotfiles[self.selectedplotfiles_rows[i]])
                V.points(self.ui.PlotMplWidget.canvas.ax,self.gradata[:,0],self.gradata[:,1],None,k=i,markers=marks,joined=join,label='#'+str(self.selectedplotfiles_rows[i]+1)+' '+datalabel)
        if self.ui.plotLogXCheckBox.checkState()!=0:
            self.ui.PlotMplWidget.canvas.ax.set_xscale('log')
        if self.ui.plotLogYCheckBox.checkState()!=0:
            self.ui.PlotMplWidget.canvas.ax.set_yscale('log')
        if self.ui.plotGridCheckBox.checkState()!=0:
            self.ui.PlotMplWidget.canvas.ax.grid(visible=True,color='r',linestyle='--')
        if self.ui.plotLegendCheckBox.checkState()!=0:
            V.legend(self.ui.PlotMplWidget.canvas.ax,loc=self.ui.plotLegendLocComboBox.currentIndex()+1)
        self.ui.PlotMplWidget.canvas.ax.set_xlabel('X', fontsize=labelsize)
        self.ui.PlotMplWidget.canvas.ax.set_ylabel('Y', fontsize=labelsize)
        self.ui.PlotMplWidget.canvas.ax.set_title('Derivative', fontsize=labelsize)
        self.ui.PlotMplWidget.canvas.ax.tick_params(labelsize=ticksize)
        self.ui.PlotMplWidget.canvas.draw()
        
    def saveGraPlotData(self): #save the derivative data
        try:
            self.saveFileName=str(QFileDialog.getSaveFileName(caption='Export the gradient (the name gets _der.txt)',
                                                              directory=self.directory)[0])
            if self.saveFileName=='':   # dialog cancelled: write nothing
                return
            fitfile=self.exportStem(self.saveFileName,('_der.txt',))+'_der.txt'
            np.savetxt(fitfile,self.gradata,fmt='%.4e\t%.4e')
        except:
            pass
    
    def setPlotScale(self): #set the scale of each data in the plot
        if len(self.selectedplotfiles_rows)==0:
            self.messageBox('Warning:: No files selected!')
        else:
            row=len(self.selectedplotfiles_rows)
            Dialog=QDialog(self)
            self.uiplotscale=uic.loadUi(resource('plotscale.ui'), Dialog)
            self.uiplotscale.scaleTW.setRowCount(row) #set the table size; 4 column is fixed
            self.uiplotscale.show()
            self.uiplotscale.scaleLabel.setText('Plot Scale Setup: X=X*Factor+Offset')
            self.uiplotscale.scaleTW.setHorizontalHeaderLabels(["X Factor","X Offset","Y Factor","Y Offset"]) #set the horizontal header
            vlabel=[]#QStringList() #set the vertical header
            for i in range(row):
                vlabel.append("#"+str(self.selectedplotfiles_rows[i]+1))
            self.uiplotscale.scaleTW.setVerticalHeaderLabels(vlabel)
            for i in range(row):  #set the initial values
                for j in range(4):
                    self.uiplotscale.scaleTW.setItem(i,j,QTableWidgetItem(str(self.plotscale[i][j])))
                    self.uiplotscale.scaleTW.item(i,j).setTextAlignment(Qt.AlignCenter)
            self.uiplotscale.scaleTW.cellChanged.connect(self.updatePlotScale)
            self.uiplotscale.closePB.clicked.connect(self.closePlotScale)
            
    def updatePlotScale(self): #update the scale of each data in the plot
        row=len(self.selectedplotfiles_rows)
        self.plotscale=[[float(str(self.uiplotscale.scaleTW.item(i,j).text())) for j in range(4)] for i in range(row)]
        self.updatePlotPlot()
        
    def closePlotScale(self): #close the plot scale window'
        self.uiplotscale.close()
        
        
    def dataPeakFit(self): #fit the data in the "Plot" work window
        self.mcafitstatus=0
        self.peakFit()
        
    def peakFit(self): #fit the data with lor and gua functions and the polynomial background
        if self.mcafitstatus==0 and len(self.selectedplotfiles_rows)!=1 and self.mcafitallstatus==0:
            self.messageBox('Warning:: Please select only one file!!')
        elif self.mcafitstatus==1 and len(self.nomMcaData)!=1 and self.mcafitallstatus==0:
            self.messageBox('Warning:: Please select only one mca frame')
        else:
            Dialog=QDialog(self)
            self.uipeakfit=uic.loadUi(resource('peakfit.ui'), Dialog)
            self.uipeakfit.show()
            try:
                self.uipeakfit.rangeLineEdit.setText(str(self.peakfitranini)+':'+str(self.peakfitranfin))
            except:
                pass
            try:
                self.uipeakfit.numberOfPeakSpinBox.setValue(len(self.fitpeakpara))
                self.uipeakfit.bgSpinBox.setValue(len(self.fitbgpara)-1)
            except:
                pass
            peakrow=self.uipeakfit.numberOfPeakSpinBox.value()
            bgrow=self.uipeakfit.bgSpinBox.value()+1
            self.uipeakfit.peakTW.setRowCount(peakrow) #set the row for peak parameter; 3 colomn is fixed
            self.uipeakfit.bgTW.setRowCount(bgrow) #set the row for bg parameters
            self.uipeakfit.peakTW.setHorizontalHeaderLabels(["Location","Intensity","Width"])
            peakvlabel=[]#QStringList()
            bgvlabel=[]#QStringList()
            for i in range(peakrow):
                peakvlabel.append("#"+str(i+1))
            self.uipeakfit.peakTW.setVerticalHeaderLabels(peakvlabel)
            for i in range(bgrow):
                bgvlabel.append("C"+str(i))
            self.uipeakfit.bgTW.setVerticalHeaderLabels(bgvlabel)

            try:
                self.fitpeakpara = self.fitpeakpara
                self.fitbgpara = self.fitbgpara
            except:
                self.fitpeakpara = [[1, 1, 1] for i in range(peakrow)]
                self.fitbgpara = [0 for i in range(bgrow)]

            self.peakparadic={}
            self.peakbgparadic={}            
            for i in range(peakrow): # set values
                for j in range(3):
                    self.uipeakfit.peakTW.setItem(i,j,QTableWidgetItem(str(self.fitpeakpara[i][j])))
                    self.peakparadic[3*i+j]=[self.fitpeakpara[i][j],False,None,None]
            for i in range(bgrow): 
                self.uipeakfit.bgTW.setItem(i,0,QTableWidgetItem(str(self.fitbgpara[i])))
                self.peakbgparadic[i]=[self.fitbgpara[i],False,None,None]
            self.updatePeakParaName()
            self.uipeakfit.closePushButton.clicked.connect(self.closePeakFit)
            self.uipeakfit.fitPushButton.clicked.connect(self.fitPeakFit)
            self.uipeakfit.numberOfPeakSpinBox.valueChanged.connect(self.modPeakPara)
            self.uipeakfit.bgSpinBox.valueChanged.connect(self.modBGPara)
            self.uipeakfit.exportFitPushButton.clicked.connect(self.savePeakFit)
            self.uipeakfit.exportParaPushButton.clicked.connect(self.savePeakPara)
            self.uipeakfit.peakTW.cellDoubleClicked.connect(partial(self.setupPeakPara, 'peak'))
            self.uipeakfit.bgTW.cellDoubleClicked.connect(partial(self.setupPeakPara,'bg'))
    
    def closePeakFit(self): # close the peak fit window
        self.uipeakfit.close()
        
    def updatePeakParaName(self): #update peak and bg para name
        self.peakparaname=[]
        self.peakbgparaname=[]
        for i in range(self.uipeakfit.peakTW.rowCount()):
            self.peakparaname=self.peakparaname+['Loc'+str(i+1),'Int'+str(i+1),'Wid'+str(i+1)]
        for i in range(self.uipeakfit.bgTW.rowCount()):
            self.peakbgparaname.append('C'+str(i))
            
    
    def modPeakPara(self): #modify peak parameter table
        diff=self.uipeakfit.peakTW.rowCount()-self.uipeakfit.numberOfPeakSpinBox.value()
        row=self.uipeakfit.peakTW.rowCount()
        if diff>0:
            for i in range(diff):
                self.uipeakfit.peakTW.removeRow(row-i-1)
                for j in range(3):
                    self.peakparadic.pop(3*(row-i-1)+j)
        else:
            for i in range(-diff):
                self.uipeakfit.peakTW.insertRow(row)
                for j in range(3):
                    self.uipeakfit.peakTW.setItem(row,j,QTableWidgetItem('1/1/1'.split('/')[j]))
                    self.peakparadic[3*row+j]=[1,False,None,None]
                row=row+1
        peakvlabel=[]
        for i in range(row-diff):
                peakvlabel.append("#"+str(i+1))
        self.uipeakfit.peakTW.setVerticalHeaderLabels(peakvlabel)
        self.updatePeakParaName()
        
        
    def modBGPara(self): #modify bg parameter table
        diff=self.uipeakfit.bgTW.rowCount()-self.uipeakfit.bgSpinBox.value()-1
        row=self.uipeakfit.bgTW.rowCount()
        if diff>0:
            for i in range(diff):
                self.uipeakfit.bgTW.removeRow(row-i-1)
                self.peakbgparadic.pop(row-i-1)
        else:
            for i in range(-diff):
                self.uipeakfit.bgTW.insertRow(row)
                self.uipeakfit.bgTW.setItem(row,0,QTableWidgetItem('0'))
                self.peakbgparadic[row]=[0,False,None,None]
                row=row+1
        bgvlabel=[]
        for i in range(row-diff):
                bgvlabel.append("C"+str(i))
        self.uipeakfit.bgTW.setVerticalHeaderLabels(bgvlabel)
        self.updatePeakParaName()
        
    def setupPeakPara(self, index):
        Dialog=QDialog(self)
        self.uipara=uic.loadUi(resource('peakpara.ui'), Dialog)
        if index=='peak':
            selrow=self.uipeakfit.peakTW.currentRow()
            selcol=self.uipeakfit.peakTW.currentColumn()
            self.paranum=selrow*3+selcol
            self.uipara.label.setText('Limits Setup of Parameter:'+self.peakparaname[self.paranum])
            if self.peakparadic[self.paranum][2]!=None: 
                self.uipara.minCB.setCheckState(2)
                self.uipara.minLE.setText(str(self.peakparadic[self.paranum][2]))
            if self.peakparadic[self.paranum][3]!=None: 
                self.uipara.maxCB.setCheckState(2)
                self.uipara.maxLE.setText(str(self.peakparadic[self.paranum][3]))
        else:
            self.paranum=self.uipeakfit.bgTW.currentRow()
            self.uipara.label.setText('Limits Setup of Parameter:'+self.peakbgparaname[self.paranum])
            if self.peakbgparadic[self.paranum][2]!=None: 
                self.uipara.minCB.setCheckState(2)
                self.uipara.minLE.setText(str(self.peakbgparadic[self.paranum][2]))
            if self.peakbgparadic[self.paranum][3]!=None: 
                self.uipara.maxCB.setCheckState(2)
                self.uipara.maxLE.setText(str(self.peakbgparadic[self.paranum][3]))
        self.uipara.show()
        self.uipara.cancelPB.clicked.connect(self.cancelPeakPara)
        self.uipara.okPB.clicked.connect(partial(self.takePeakPara,index))
        
    def cancelPeakPara(self):
        self.uipara.close()
        
    def takePeakPara(self, index):
        if self.uipara.minCB.checkState()!=0 and self.uipara.maxCB.checkState()!=0 and float(self.uipara.minLE.text())>float(self.uipara.maxLE.text()):
            self.messageBox("Error:: Low constrain must be smaller than high constrain!!!")
        else:
            if index=='peak':
                if self.uipara.minCB.checkState()!=0:
                    self.peakparadic[self.paranum][2]=float(self.uipara.minLE.text())
                else:
                    self.peakparadic[self.paranum][2]=None
                if self.uipara.maxCB.checkState()!=0:
                    self.peakparadic[self.paranum][3]=float(self.uipara.maxLE.text())
                else:
                    self.peakparadic[self.paranum][3]=None
            else:
                if self.uipara.minCB.checkState()!=0:
                    self.peakbgparadic[self.paranum][2]=float(self.uipara.minLE.text())
                else:
                    self.peakbgparadic[self.paranum][2]=None
                if self.uipara.maxCB.checkState()!=0:
                    self.peakbgparadic[self.paranum][3]=float(self.uipara.maxLE.text())
                else:
                    self.peakbgparadic[self.paranum][3]=None
            self.uipara.close()
        
    def fitPeakFit(self):
        if (self.mcafitallstatus!=0 or self.mcafitstatus!=0) and (len(self.selectedMcaScanNums)==0 or any(i not in self.nomMcaData for i in self.selectedMcaScanNums)):
            self.messageBox('The MCA frames this fit was opened for are no longer selected. Please select them again.')
            return
        if self.mcafitallstatus==0 and self.mcafitstatus==0 and len(self.selectedplotfiles_rows)!=1:
            self.messageBox('Please select one file in the "Plot" tab to fit.')
            return
        if self.mcafitallstatus==0:
            if self.mcafitstatus==0:
                data=np.loadtxt(str(self.plotfiles[self.selectedplotfiles_rows[0]]), comments='#')
#                self.ui.PlotMplWidget.canvas.ax.clear()
#                self.ui.PlotMplWidget.canvas.ax.errorbar(data[:,0],data[:,1],data[:,2],fmt='o-')
            else:
                data=self.nomMcaData[self.selectedMcaScanNums[0]]
            self.fitPeak(data)
        else:  #for mca data fit all
           # print self.selectedMcaScanNums
           # print self.nomMcaData
            self.mcaIntData=[]
            self.noteMcaIntOrigin()
            self.forgetMcaElements()
            self.ui.mcaDataListWidget.clear(); self.restoreMcaListToolTip()     # legacy fits: no fit chosen
            for i in range(len(self.selectedMcaScanNums)):
                data=self.nomMcaData[self.selectedMcaScanNums[i]]
                self.mcafitstatus==1
                self.mcaLabelOne=str(i+1)
                success=self.fitPeak(data,num=i)
                if success:
                    self.mcaAcceptPeak(num=i)
            self.mcafitallstatus=0
            self.uipeakfit.close()
        
    
    def fitPeak(self,data, num=0): #fit the peak
        data=data[np.argsort(data[:,0])]
        try:
            ini=max(float(str(self.uipeakfit.rangeLineEdit.text()).split(':')[0]),data[0][0])
            fin=min(float(str(self.uipeakfit.rangeLineEdit.text()).split(':')[1]),data[-1][0])
        except:
            self.messageBox('Warning: Please input the fit range with the format "0:1"!')
            self.uipeakfit.rangeLineEdit.setText('0:1')
            return

        self.peakfitranini=float(str(self.uipeakfit.rangeLineEdit.text()).split(':')[0])
        self.peakfitranfin=float(str(self.uipeakfit.rangeLineEdit.text()).split(':')[1])
        data1=data[np.where(np.logical_and(data[:,0]>=ini,data[:,0]<=fin))]
        if len(data1)==0:
            self.messageBox('Warning: There is no data within the fit range!')
            return
        peaknumber=self.uipeakfit.numberOfPeakSpinBox.value()
        peaktype=str(self.uipeakfit.peakTypeComboBox.currentText())
        bgorder=self.uipeakfit.bgSpinBox.value()
        x=data1[:,0]
        y=data1[:,1]
        yerr=data1[:,2]
        try:
            yerr[yerr==0]=np.min(yerr[np.nonzero(yerr)]) #replace zero with minumun nonzero value
        except:
            yerr[yerr == 0]=1
            self.messageBox('All error bar values are zero, replacing them by 1')
        x0=np.linspace(x[0],x[-1],len(x)*10)
        self.fitpeakpara=[[float(str(self.uipeakfit.peakTW.item(i,j).text())) for j in range(3)] for i in range(peaknumber)]
        if peaknumber==1:
            inten=np.max(y)
            locat=np.sum(x*y)/np.sum(y)
            width=np.sqrt(np.sum(y*(x-locat)**2)/np.sum(y)/2)
            self.fitpeakpara=[[locat,inten,width]]
        self.fitbgpara=[float(str(self.uipeakfit.bgTW.item(i,0).text())) for i in range(bgorder+1)]
        if self.mcafitstatus!=0 or self.mcafitallstatus!=0:   # for fluorescence fitting 
            if peaktype=='Gaussian':        
                p=[[value for sublist in self.fitpeakpara for value in sublist],self.fitbgpara]
                flag=[0,peaknumber]
            else:
                p=[[value for sublist in self.fitpeakpara for value in sublist],self.fitbgpara]
                flag=[1,peaknumber]
            p0=[float(value) for sublist in p for value in sublist]
            pfit,pcov,info,errmsg,ier=leastsq(self.peakres,p0,args=(x,y,yerr,flag), full_output=1)

            if (ier>4 or pcov is None):
                self.messageBox("Could NOT fit Frame #"+str(num)+"!")
                return False
            #print(pcov)
            #print(info,errmsg,ier)
            residual=self.peakres(pfit,x,y,yerr,flag)
            self.chisquare=np.sum(residual**2)/(len(x)-len(p0))
            self.peakFitResiduals=(np.array(x,float),np.array(residual,float),float(self.chisquare))   # F74
            self.fiterror=[np.sqrt(self.chisquare*pcov[i,i]) for i in range(len(p0))]
            if flag[0]==0:
                self.peakfitdatay=sum(self.gaufun(x0,pfit[3*i:3*i+3]) for i in range(flag[1]))+self.polyfun(x0,pfit[3*flag[1]:])
            else:
                self.peakfitdatay=sum(self.lorfun(x0,pfit[3*i:3*i+3]) for i in range(flag[1]))+self.polyfun(x0,pfit[3*flag[1]:])
            self.peakfitdata=[[x0[i],self.peakfitdatay[i]] for i in range(len(x0))]
            #return True
        else: # regluar fitting 
            self.fitpeakpara=[value for sublist in self.fitpeakpara for value in sublist]
            for i in range(3*peaknumber):
                self.peakparadic[i][0]=self.fitpeakpara[i]
            for i in range(bgorder+1):
                self.peakbgparadic[i][0]=float(str(self.uipeakfit.bgTW.item(i,0).text()))
            index=self.uipeakfit.peakTW.selectionModel().selectedIndexes()  #get selected cell for peak
            bgindex=self.uipeakfit.bgTW.selectionModel().selectedIndexes() #get selected cell for bg 
            selrows=[self.uipeakfit.peakTW.row(self.uipeakfit.peakTW.itemFromIndex(index[i])) for i in range(len(index))] #get selected cells for peak and bg
            selcols=[self.uipeakfit.peakTW.column(self.uipeakfit.peakTW.itemFromIndex(index[i])) for i in range(len(index))]
            selbgrows=[self.uipeakfit.bgTW.row(self.uipeakfit.bgTW.itemFromIndex(bgindex[i])) for i in range(len(bgindex))]
            #print selrows, selcols, selbgrows
            selparas=[3*selrows[i]+selcols[i] for i in range(len(selrows))]
            for i in range(len(self.peakparadic)):  #set selected peak parameters to be varied
                if i in selparas:
                    self.peakparadic[i][1]=True
                else:
                    self.peakparadic[i][1]=False
            for i in range(len(self.peakbgparadic)):  #set selected bg paramenter to be varied
                if i in selbgrows:
                    self.peakbgparadic[i][1]=True
                else:
                    self.peakbgparadic[i][1]=False
                
            from lmfit import minimize, Parameters, fit_report     # here, not at the top: lmfit brings pandas (#412)
            self.peakparameter=Parameters()  #set up the parameter for lmfit
            for i in range(len(self.peakparadic)):
                self.peakparameter.add(self.peakparaname[i], value=self.peakparadic[i][0],vary=self.peakparadic[i][1],min=self.peakparadic[i][2],max=self.peakparadic[i][3])
            for i in range(len(self.peakbgparadic)):
                self.peakparameter.add(self.peakbgparaname[i], value=self.peakbgparadic[i][0],vary=self.peakbgparadic[i][1],min=self.peakbgparadic[i][2],max=self.peakbgparadic[i][3])
            
            self.peakresult=minimize(self.peak2min, self.peakparameter, args=(x,y,yerr))
            print(fit_report(self.peakresult))
            self.peakFitResiduals=(np.array(x,float),np.array(self.peak2min(self.peakresult.params,x,y,yerr),float),
                                   float(self.peakresult.redchi))   # F74: the residuals the fit minimised

            peakfitres=[self.peakresult.params[self.peakparaname[i]].value for i in range(peaknumber*3)]
            bgfitres=[self.peakresult.params[self.peakbgparaname[i]].value for i in range(bgorder+1)]
            if peaktype=='Gaussian':
                self.peakfitdatay=sum(self.gaufun(x0,peakfitres[3*i:3*i+3]) for i in range(peaknumber))+self.polyfun(x0,bgfitres)
            else:
                self.peakfitdatay=sum(self.lorfun(x0,peakfitres[3*i:3*i+3]) for i in range(peaknumber))+self.polyfun(x0,bgfitres)
            self.peakbgfitdata=[[x0[i],self.polyfun(x0[i],bgfitres)] for i in range(len(x0))]
            self.peakfitdata=[[x0[i],self.peakfitdatay[i]] for i in range(len(x0))]
        if self.mcafitstatus==0 and self.mcafitallstatus==0:
            self.fitplotstatus=1
            self.updatePlotPlot()
#            self.ui.PlotMplWidget.canvas.ax.plot(x0,self.peakfitdatay,'r-')
#            self.ui.PlotMplWidget.canvas.draw()
        elif self.mcafitstatus!=0 and self.mcafitallstatus==0:
            self.mcafitplotstatus=1
            self.updateMcaPlotData()
        else:
            # #475: Fit All steps through the frames on the spectra panel: each spectrum and its fit (red, on top),
            # zoomed on the fit, no residuals, the legend upper left, as before
            fit=np.array(self.peakfitdata)
            xran=np.abs(fit[:,0][-1]-fit[:,0][0])
            yran=np.max(fit[:,1])-np.min(fit[:,1])
            view=((fit[:,0][0]-0.25*xran,fit[:,0][-1]+0.25*xran),(np.min(fit[:,1])-0.2*yran,np.max(fit[:,1])+0.2*yran))
            self.mcaSpectra.show_plot(dict(
                spectra=[dict(x=data[:,0],y=data[:,1],e=data[:,2],label=self.mcaLabelOne)],
                fits=[dict(x=x0,y=self.peakfitdatay,colour='r',style='-',width=1.5,name='',legend=False,z=2.0)],
                legend=True,legend_loc=2,title='Fluorescence Spectrum',xlabel='Energy',ylabel='Intensity'),view=view)
            self.mcaSpectra.set_markers([])
            self.mcaSpectra.repaint_now()
            time.sleep(0.25)
        #self.fitpeakpara=[[pfit[3*i],pfit[3*i+1],abs(pfit[3*i+2])] for i in range(peaknumber)]
        #self.fitbgpara=[pfit[3*peaknumber+i] for i in range(bgorder+1)]
        if self.mcafitstatus!=0 or self.mcafitallstatus!=0:   # for fluorescence fitting 
            self.fitpeakpara=[[pfit[3*i],pfit[3*i+1],abs(pfit[3*i+2])] for i in range(peaknumber)]
            self.fitbgpara=[pfit[3*peaknumber+i] for i in range(bgorder+1)]
            for i in range(peaknumber): # set values
                for j in range(3):
                    self.uipeakfit.peakTW.setItem(i,j,QTableWidgetItem(str(float('%.4g' % self.fitpeakpara[i][j]))))
            for i in range(bgorder+1): 
                    self.uipeakfit.bgTW.setItem(i,0,QTableWidgetItem(str(float('%.4g' % self.fitbgpara[i]))))
            self.uipeakfit.chiLineEdit.setText(str(float('%.3f' % self.chisquare)))
            return True
        else:    # for regular fitting
            for i in range(peaknumber): # set values
                for j in range(3):
                    self.uipeakfit.peakTW.setItem(i,j,QTableWidgetItem(str(float('%.4g' % peakfitres[3*i+j]))))
            for i in range(bgorder+1): 
                    self.uipeakfit.bgTW.setItem(i,0,QTableWidgetItem(str(float('%.4g' % bgfitres[i]))))
            self.uipeakfit.chiLineEdit.setText(str(float('%.3f' % self.peakresult.redchi)))
    
    def gaufun(self,x,p):
        return abs(p[1])*np.exp(-(x-p[0])**2/2/p[2]**2)
        
    def lorfun(self,x,p):
        return abs(p[1])/(1+(x-p[0])**2/p[2]**2)

    def polyfun(self,x,p):
        if self.uipeakfit.invCheckBox.checkState()!=0:
            return sum([p[i]/x**i for i in range(len(p))])
        else:
            return sum([p[i]*x**i for i in range(len(p))])
        
    def peak2min(self, params, x, y, yerr):
        peakrow=self.uipeakfit.numberOfPeakSpinBox.value()
        peaktype=str(self.uipeakfit.peakTypeComboBox.currentText())
        bgrow=self.uipeakfit.bgSpinBox.value()
        peakpara=[params[self.peakparaname[i]].value for i in range(peakrow*3)]
        bgpara=[params[self.peakbgparaname[i]].value for i in range(bgrow+1)]
       # print peakpara, bgpara
        sum=self.polyfun(x,bgpara)        
        for i in range(peakrow):
            if peaktype=='Gaussian':
                sum=sum+self.gaufun(x,peakpara[3*i:3*i+3])
            else:
                sum=sum+self.lorfun(x,peakpara[3*i:3*i+3])
        return (y-sum)/yerr
        
    def peakres(self,p,x,y,yerr,flag): #define gauss and lorent  
        sum=self.polyfun(x,p[3*flag[1]:])        
        if flag[0]==0:
            for i in range(flag[1]):
                sum=sum+self.gaufun(x,p[3*i:3*i+3])
        else:
            for i in range(flag[1]):
                sum=sum+self.lorfun(x,p[3*i:3*i+3])
        return (y-sum)/yerr
    
    def savePeakFit(self): # save fit data
        if not hasattr(self,'peakfitdata'):
            self.messageBox('There is no fit to save yet; press "Fit" first.')
            return
        self.saveFileName=str(QFileDialog.getSaveFileName(caption='Export the fitted curve (the name gets _fit.txt)',
                                                          directory=self.directory)[0])
        if self.saveFileName=='':
            return
        self.saveFileName=self.exportStem(self.saveFileName,('_fit.txt',))
        fitfile=self.saveFileName+'_fit.txt'
       # print self.peakfitdata
        np.savetxt(fitfile,self.peakfitdata,fmt='%.4e\t%.4e')

    def savePeakPara(self): # save fit parameters
        if not hasattr(self,'peakresult'):
            # MCA fits use a different fitter that keeps no parameter report
            self.messageBox('Fit parameters can be saved after fitting a file in the "Plot" tab. For fluorescence fits use "Accept" and export the intensities.')
            return
        if len(self.selectedplotfiles_rows)==0:
            self.messageBox('Please select the fitted file in the "Plot" tab first.')
            return
        self.saveFileName=str(QFileDialog.getSaveFileName(caption='Export the fit parameters (the name gets _par.txt)',
                                                          directory=self.directory)[0])
        if self.saveFileName=='':
            return
        self.saveFileName=self.exportStem(self.saveFileName,('_par.txt',))
        params=self.peakresult.params

        def num(v):     # lmfit leaves stderr None for a fixed parameter, or when it cannot estimate it
            return format(v,'.3e') if v is not None else 'nan'

        def line(label,name,dic):
            p=params[name]
            return '%s:\t%s\t%s\t%s\t%s\t%s\n' % (label,num(p.value),dic[1],num(p.stderr),dic[2],dic[3])
        with open(self.saveFileName+'_par.txt','w') as fid:
            fid.write('Data File:\t'+os.path.basename(str(self.plotfiles[self.selectedplotfiles_rows[0]]))+'\n')
            fid.write('Peak Type:\t'+str(self.uipeakfit.peakTypeComboBox.currentText())+'\n')
            fid.write('# of Peaks:\t'+str(int(len(self.peakparaname)/3))+'\n')
            fid.write('BG Order:\t'+str(len(self.peakbgparaname)-1)+'\n')
            fid.write('Chi_Square:\t'+str(float('%.4f' % self.peakresult.redchi))+'\n')
            fid.write('*********************\n')
            fid.write('\t\tValue\t\tVary\tStderr\t\tMin\tMax\n')
            for i in range(int(len(self.peakparaname)/3)):
                for k,what in enumerate(('pos','int','wid')):
                    fid.write(line('Peak #%d %s' % (i+1,what),self.peakparaname[i*3+k],self.peakparadic[i*3+k]))
            for i in range(len(self.fitbgpara)):
                fid.write(line('Background C%d' % i,self.peakbgparaname[i],self.peakbgparadic[i]))
        
########################  for 2d plot######################

    def update2dPlotFile(self): #update 2dplot files in the listwidget
        self.ui.twodPlotFileListWidget.clear()
        for i in range(len(self.twodplotfiles)):
            self.ui.twodPlotFileListWidget.addItem('#'+str(i+1)+self.halftab+paths.short(self.twodplotfiles[i]))

    def add2dPlotFile(self): #add plot files into the listwidget and deselect all ref files in the listwidget
        f=QFileDialog.getOpenFileNames(caption='Select Multiple Files to import', directory=self.directory, filter='Files (*.*)')[0]
        self.twodplotfiles=self.twodplotfiles+list(map(str, f))
        self.update2dPlotFile()
        
    def updateSelected2dPlotFile(self): #update the selected data files in the listwidget
        selected2dplotfiles=self.ui.twodPlotFileListWidget.selectedItems()
        self.selected2dplotfiles_rows=[]
        for item in selected2dplotfiles:
            self.selected2dplotfiles_rows.append(self.ui.twodPlotFileListWidget.row(item))
        self.selected2dplotfiles_rows.sort()
        if len(self.selected2dplotfiles_rows)!=0:
            self.update2dPlotData()
        
    def remove2dPlotFile(self): #remove plot files in the listwidget and deselect all ref files in the listwidget
        items=self.ui.twodPlotFileListWidget.selectedItems()
        items.reverse()
        for item in items:
            self.twodplotfiles.pop(self.ui.twodPlotFileListWidget.row(item))
        self.ui.twodPlotFileListWidget.clear()
        self.update2dPlotFile()        
     
    def update2dPlotData(self):
        if len(self.selected2dplotfiles_rows)==0:   # no 2d file selected: nothing to redraw
            return
        data=np.loadtxt(str(self.twodplotfiles[self.selected2dplotfiles_rows[0]]), comments='#')
        x=np.unique(data[:,0])
        y=np.unique(data[:,1])
        if len(x)*len(y)!=len(data) or len(x)==1 or len(y)==1:
            self.messageBox('Warning:: The selected data file is not in 2d data format!')
        else:
            self.plot2dindex=0
            self.data2dint=np.reshape(data[:,2],(len(y),len(x)))
            self.extent=[x[0],x[-1],y[0],y[-1]]
            self.Zdata=self.data2dint
            self.data2dx, self.data2dy=np.meshgrid(x,y)
            self.imageMax=np.max(self.data2dint)
            self.imageMin=np.min(self.data2dint[np.where(self.data2dint>0)])
            self.ui.twodMaxLineEdit.setText(str(self.imageMax)) #set the vmax/vmin in the lineedit and slider 
            self.ui.twodMinLineEdit.setText(str(self.imageMin))
            self.ui.twodMaxHorizontalSlider.setValue(int(float(self.ui.twodMaxLineEdit.text())*100/(self.imageMax-self.imageMin)))
            self.ui.twodMinHorizontalSlider.setValue(int(float(self.ui.twodMinLineEdit.text())*100/(self.imageMax-self.imageMin)))
            self.update2dPlotPlot()
            
    def update2dMaxSlider(self):
        self.ui.twodMaxLineEdit.setText(str(self.ui.twodMaxHorizontalSlider.value()*(self.imageMax-self.imageMin)/100.0))
        self.ui.twodMinHorizontalSlider.setMaximum(int(float(self.ui.twodMaxLineEdit.text())*100.0/(self.imageMax-self.imageMin)))
       # print 'I ma here'
        self.update2dPlotPlot()
        
    def update2dMinSlider(self):
        self.ui.twodMinLineEdit.setText(str(self.ui.twodMinHorizontalSlider.value()*(self.imageMax-self.imageMin)/100.0))
        self.update2dPlotPlot()
        
    def update2dIntPolData(self):
        if len(self.selected2dplotfiles_rows)==0:
            self.messageBox('Please add and select a 2d data file first!')
        else:
            self.plot2dindex=1            
            pointden=self.ui.twodDenFacSpinBox.value()
            fint=interp1d(self.data2dx[0], self.data2dint, kind='linear')
            newdata2dx=np.linspace(self.data2dx[0][0],self.data2dx[0][-1],len(self.data2dx[0])*pointden)
            self.intpoldata2dint=fint(newdata2dx)
            self.Zdata = self.intpoldata2dint
           # print np.min(self.intpoldata2dint), np.min(self.data2dint)
            self.update2dPlotPlot()
    
    def update2dPlotPlot(self):
        if self.plot2dindex is None:   # nothing plotted yet: display options do nothing
            return
        self.ui.twodPlotMplWidget.canvas.fig.clf()
        cmap=str(self.ui.twodCMapComboBox.currentText())
        vmax=float(self.ui.twodMaxLineEdit.text())
        vmin=float(self.ui.twodMinLineEdit.text())
        labelsize=self.ui.twodLabelSizeSpinBox.value()
        ticksize=self.ui.twodTickSizeSpinBox.value()
        self.plot2dax=self.ui.twodPlotMplWidget.canvas.fig.add_subplot(1,1,1)
        self.plot2dax.set_xlabel(r'$Q_{xy}$'+' '+r'$[\AA^{-1}]$', fontsize=labelsize)
        self.plot2dax.set_ylabel(r'$Q_{z}$'+' '+r'$[\AA^{-1}]$', fontsize=labelsize)
        if self.plot2dindex==0:
            if self.ui.twodLogIntCheckBox.checkState()!=0:
                self.plot2d_p=mesh(self.plot2dax,self.data2dx, self.data2dy, np.log10(self.data2dint),cmap=cmap,vmin=np.log10(vmin), vmax=np.log10(vmax))
            else:
                self.plot2d_p=mesh(self.plot2dax,self.data2dx, self.data2dy, self.data2dint, cmap=cmap, vmin=vmin, vmax=vmax)
            self.plot2dax.set_xlim((np.min(self.data2dx),np.max(self.data2dx)))
            self.plot2dax.set_ylim((np.min(self.data2dy),np.max(self.data2dy)))
        else:
            interpol=str(self.ui.twodIntPolComboBox.currentText())
            if self.ui.twodLogIntCheckBox.checkState()!=0:
                self.plot2d_p=self.plot2dax.imshow(np.log10(self.intpoldata2dint),interpolation=interpol,extent=self.extent,cmap=cmap,vmin=np.log10(vmin), vmax=np.log10(vmax), aspect='auto', origin='lower')
            else:
                self.plot2d_p=self.plot2dax.imshow(self.intpoldata2dint,interpolation=interpol,extent=self.extent,cmap=cmap,vmin=vmin, vmax=vmax, aspect='auto', origin='lower')
        if self.ui.twodColBarCheckBox.checkState()!=0:
            cb=self.ui.twodPlotMplWidget.canvas.fig.colorbar(self.plot2d_p)
            cb.ax.tick_params(labelsize=ticksize)
        self.plot2dax.tick_params(labelsize=ticksize)
        self.plot2dax.format_coord=self.format_pil_coord
        self.ui.twodPlotMplWidget.canvas.draw()
    
    
        
        


def same_file(a,b):
    """Whether two paths name one file (either may be None)."""
    if not a or not b:
        return False
    return os.path.normcase(os.path.abspath(str(a)))==os.path.normcase(os.path.abspath(str(b)))


def make_window(ngui=True):
    """The old window as the program starts it (LSS_Reader.create_app; the Experiment layout's Switch to the old GUI
    when it was opened alone): titled, its icon, and the process-wide error handler reporting to it (reader_log).
    ``ngui``: as MainWindow's."""
    w=MainWindow(ngui=ngui)
    w.setWindowTitle('LSS-Reader')
    w.setWindowIcon(QIcon(resource('logo.png')))
    reader_log.install_excepthook(context=w.sessionContext,report=w.reportFailure)
    return w
