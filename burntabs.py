"""The burn test in the main window: the GID and Burn test tabs, the burn trends, the dose-or-time verdict, the model
comparison, their plots, export and save, and the legacy Pilatus and GID burn plots (#525).

Moved out of mainwindow.py verbatim (#525, as #465 plan 3 moved Preferences): ``BurnTabs`` holds the methods, and
``MainWindow`` inherits them, so ``self.burn...`` calls, signal connections and the tests' spies are unchanged. The
methods still work on the window's state (``self.ui``, ``self.uipdburn``, ``self.prefs``, ...); the numbers come
from ``lss_core`` (``burn``, ``trends``, ``dose``, ``reciprocity``). tests/test_gui_burn_tabs_fingerprint.py proves
that the tabs are built as before.

What stays in mainwindow.py: ``specExperiment`` and the monitor rule (``monitorDoubt``, ``monitorDoubtNotes``), which
every reduction uses, and the burn options of the Reduction options.
"""
import dataclasses
import os

import matplotlib as mpl
import numpy as np
from PyQt5 import uic
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtCore import Qt as _QtNS
from PyQt5.QtWidgets import QApplication, QDialog, QFileDialog
from scipy.optimize import curve_fit

from lss_core import burn as burnmod
from lss_core import progress as progressmod
from lss_core import trends as trendmod
from lss_core.errors import script_kw
from lss_core.naming import listText
from lss_core.resources import resource
from mplwidget import MplWidget
from views import addendumtip
from views import plot as V


class BurnRestart(Exception):
    """#302: a burn test being measured is stopped (a setting changed) to start again."""


class BurnTabs:
    """The burn test's methods of ``MainWindow`` (see the module's docstring)."""

    def gidAutoBurn(self,scan):
        """#431 (the owner, 2026-12-03: "The burn test should start processing automatically"): the burn test of a
        static-angle GID burn just shown on the GID tab, measured in the Burn test tab while the GID tab stays in
        front. Not when the selection has changed since, nor while a burn test is measuring (its Burn test button
        starts one). LSS_READER_GID_AUTO_BURN=0 never starts it (#439: the test session, where every test that shows
        a GID burn would measure every frame; the tests of the burn test turn it on)."""
        if os.environ.get('LSS_READER_GID_AUTO_BURN','1')=='0':
            return
        if getattr(self,'pilKind','')!='burn-gid' or (getattr(self,'gidBurnState',{}) or {}).get('scan')!=scan:
            return
        if getattr(self,'_burnRunning',False):
            return
        self.burnStayOnTab=True
        try:
            self.pilBurnTest()
        finally:
            self.burnStayOnTab=False

    def pilBurnTest(self):
        if self.det!='Pilatus' or len(self.selectedPilFramesNums)==0:
            self.messageBox('Please select the Pilatus images of a burn test scan first!')
            return
        self.pilSelectedQxs=[self.pilFileQxs[i] for i in self.selectedPilFramesNums]
        same={}       # F98: several burns at once, each scan's frames at one Qz and Qx
        for i in self.selectedPilFramesNums:
            same.setdefault(self.pilScanNum[i],set()).add((self.pilFileQzs[i],self.pilFileQxs[i]))
        if any(len(v)!=1 for v in same.values()):
            self.messageBox('Warning: not a burn test: the selected frames of scan%s %s move in Qz or Qx.'
                            % ('s' if len(same)>1 else '',listText(sorted(int(k) for k,v in same.items() if len(v)!=1))))
        else:
            self.showBurnTab(self.buildBurnDialog())       # #302: a tab of its own (a dock until 2026-11-30)
            self.gidBandToBurn()
            self.burnTrends()

    def buildBurnDialog(self):
        """The burn-test dialog: the Trends tab (default) and the legacy plots."""
        Dialog=QDialog(self)
        self.uipdburn=uic.loadUi(resource('pdburn.ui'), Dialog)
        self.uipdburn.gidComboBox.activated.connect(self.pilGidBurn)      # legacy GID burn analysis
        self.uipdburn.refPushButton.clicked.connect(self.pilRefBurn)      # legacy REF burn analysis
        self.uipdburn.closePushButton.clicked.connect(self.pilBurnClose)
        self.setupBurnTrends()
        return self.uipdburn

    def pilBurnClose(self):
        self.uipdburn.close()

    # ---- the GID tab and the Burn test tab (#302, the owner, 2026-11-30) ----

    def initGidBurnTabs(self):
        """Two tabs after Pilatus: GID (a static-angle GID burn's first and last frames, the fits of their line
        cuts, the band of Qz summed; gidtab.GidTab) and Burn test (the burn test's page, built by Burn Test; until
        2026-11-30 a dock)."""
        from gidtab import GidTab
        from PyQt5.QtWidgets import QScrollArea, QLabel
        tabs=self.ui.PlotWidget
        k=tabs.indexOf(self.ui.pilatusTab)
        self.gidTab=GidTab(tabs)
        self.keepSplitter(self.gidTab.splitter,[500,400],'Drag to share the height between the first and last frames '
                          '(above) and their line cuts (below); kept between sessions',least=120)
        tabs.insertTab(k+1,self.gidTab,'GID')
        addendumtip.tab_tip(tabs,self.gidTab,'A static-angle GID scan: its first and last frames, the Qz band of each '
                            'line cut, and the burn test\'s fits of those cuts.','burn.plot-tab-gid')
        self.burnTab=QScrollArea(tabs)
        self.burnTab.setObjectName('burnTab')
        self.burnTab.setWidgetResizable(True)
        lab=QLabel('Select the frames of a burn scan (one angle, several frames) and press Burn Test on the Pilatus '
                   'tab, or Burn test on the GID tab.',self.burnTab)
        lab.setAlignment(Qt.AlignCenter)
        lab.setWordWrap(True)
        self.burnTab.setWidget(lab)
        tabs.insertTab(k+2,self.burnTab,'Burn test')
        addendumtip.tab_tip(tabs,self.burnTab,'The burn test: the frames measured, the trends over time or dose, the '
                            'frames\' fits, dose or time across burns, and the models compared.',
                            'burn.plot-tab-burn-test')
        self.gidTab.bandChanged.connect(lambda lo,hi: self.showGidBurn(band=(lo,hi)))
        self.gidTab.autoBand.connect(lambda: self.showGidBurn())
        self.gidTab.burnRequested.connect(self.pilBurnTest)
        self.gidBurnState={}

    def showBurnTab(self,dialog):
        """The burn test's page (the dialog built as before, the same object for the code that uses it) in the
        Burn test tab, shown at once so that the points can be drawn as they come in."""
        page=self.burnTab
        if page.widget() is not dialog:
            old=page.takeWidget()
            if old is not None:
                old.hide()
                old.deleteLater()
            dialog.setWindowFlags(Qt.Widget)
            page.setWidget(dialog)
        if hasattr(dialog,'closePushButton'):
            dialog.closePushButton.hide()           # a tab is left by another tab, not closed
        dialog.show()
        if not getattr(self,'burnStayOnTab',False):  # #431: a burn started by itself leaves the GID tab in front
            self.ui.PlotWidget.setCurrentWidget(page)
        QApplication.processEvents()
        return page

    def gidBurnKeywords(self,scan,frames,rows):
        """Experiment.burn's keywords for the GID tab's measurement: the burn options (Preferences) and the
        window's geometry fields, the band's rows ('mean': the burn test's own choice), no companion reading."""
        o=self.burnOptions()
        kw=dict(points=[int(self.pilFrameNum[i]) for i in frames if int(self.pilScanNum[i])==scan],
                estimator=o['estimator'],rows=rows if rows is not None else 'mean',companion=False)
        if o['estimator']=='fit':
            kw['fit']=dataclasses.replace(self.peakFitOptions,n_peaks=1)
        if self.ui.pilSpecCheckBox.checkState()==0:
            t=str(self.ui.pilDBPosLineEdit.text()).split(',')
            try:
                kw['db_pos']=(float(t[0]),float(t[-1]))
            except (ValueError,IndexError):     # an empty or half-typed field (the sweep's random walk, 2026-12-02)
                self.notify('The direct-beam position is not a number: the SPEC values are used.',title='GID')
        if int(self.ui.pilBPCiteSpinBox.value())!=0:
            kw['bad_pixel_iterations']=int(self.ui.pilBPCiteSpinBox.value())
            kw['bad_pixel_factor']=int(self.ui.pilBPCfacSpinBox.value())
        return kw

    def showGidBurn(self,band=None):
        """The GID tab for the selected static-angle GID frames: the first and last frames in Q with the band of Qz
        summed, and their line cuts with the fits the burn test makes of them (Experiment.burn, stopped once
        every frame is fitted: no trends here). ``band``: (Qz low, high) chosen by the user, else the burn test's
        own rows (the mean frame's signal). The tab is brought to the front."""
        tab=getattr(self,'gidTab',None)
        frames=list(self.selectedPilFramesNums)
        if tab is None or len(frames)<3 or not getattr(self,'specFileName',None):
            return
        scan=int(self.pilScanNum[frames[0]])
        try:
            self.pilGeometry()
            ext=self.pilExtents('Q')
        except Exception as e:
            tab.empty('The frames\' geometry is not known (%s).' % e)
            return
        nrows=float(self.pilatus.NROWS)
        y0,y1=float(ext[2][0]),float(ext[3][0])       # Qz of the first and last rows of the first frame

        def qz_of(row):
            return y0+row/(nrows-1)*(y1-y0)

        def row_of(qz):
            return (qz-y0)/(y1-y0)*(nrows-1)
        rows=None
        if band is not None:
            r=sorted(int(round(row_of(v))) for v in band)
            rows=(max(r[0],0),min(r[1],int(nrows)-1))
        kw=self.gidBurnKeywords(scan,frames,rows)
        got={'details':[]}

        class Measured(Exception):
            pass

        def progress(stage,*a):
            if stage=='profiles':
                got['res']=a[0]
            elif stage=='fit':
                k,n,_v,ref,det=a
                got['details'].append(det)
                got['ref']=ref
                if k==n-1:
                    raise Measured()          # the trends are the Burn test tab's
        tab.status('Measuring the line cuts of S# %d…' % scan)
        QApplication.processEvents()
        try:
            self.burnExperiment().burn(scan,errors=self.errorModel,progress=progress,**kw)
        except Measured:
            pass
        except (ValueError,KeyError,OSError) as e:
            tab.empty('S# %d: not measured (%s).' % (scan,e))
            return
        res,dets=got.get('res'),got['details']
        if res is None or len(dets)<len(res.profiles):
            tab.empty('S# %d: the line cuts could not be fitted.' % scan)
            return
        r0,r1=res.rows
        qband=tuple(sorted((qz_of(r0),qz_of(r1))))
        last=len(frames)-1
        imgs=[]
        for j,tag in ((0,'first'),(last,'last')):
            i=frames[j]
            imgs.append((self.pilFrameNormalised(i)[0],[float(ext[0][j]),float(ext[1][j]),float(ext[2][j]),
                                                         float(ext[3][j])],
                         'S# %d pt %d (%s frame)' % (scan,int(self.pilFrameNum[i]),tag)))
        from lss_core import burn as _burn
        est=_burn.ESTIMATOR_NAMES.get(_burn.canonical(kw['estimator']),kw['estimator'])
        info='S# %d · %d frames at one angle (a GID burn test) · rows %d–%d summed' % (scan,len(res.profiles),r0,r1)
        tab.show_burn(imgs,[res.profiles[0],res.profiles[-1]],got['ref'],[dets[0],dets[-1]],qband,res.rows,info,
                      fontsize=mpl.rcParams['font.size'],log=self.ui.pilLogIntCheckBox.isChecked(),
                      cmap=str(self.ui.pilCMapComboBox.currentText()))
        chis=[float(d.get('chi2_dof',float('nan'))) for d in dets]
        tab.status('Reading: %s · window Qxy %.4g–%.4g Å⁻¹ · χ²/dof of the %d fits: median %.2f, %.2f–%.2f. The burn '
                   'test fits every frame this way; Burn test measures them all and fits their trends.'
                   % (est,got['ref']['window'][0],got['ref']['window'][1],len(chis),float(np.nanmedian(chis)),
                      float(np.nanmin(chis)),float(np.nanmax(chis))),
                   'Each frame\'s line cut is the sum of detector rows %d–%d (Qz %.4g–%.4g Å⁻¹) across the columns, '
                   'per Monc, in Qxy. Its strongest peak is fitted in the window; the reading %r measures the '
                   'intensity, position and FWHM of the peak (lss_core.burn.measure_gid).' % (r0,r1,qband[0],
                                                                                                qband[1],est))
        self.gidBurnState=dict(scan=scan,rows=tuple(res.rows),typed=band is not None)
        self.ui.PlotWidget.setCurrentWidget(tab)

    def gidBandToBurn(self):
        """A band set on the GID tab goes to the Burn test (its rows, typed) for the same scan."""
        st=getattr(self,'gidBurnState',{}) or {}
        u=getattr(self,'uipdburn',None)
        if not st.get('typed') or u is None or not hasattr(u,'burnRowsAutoCheckBox'):
            return
        if st.get('scan') not in self.burnScans():
            return
        u.burnRowsAutoCheckBox.setChecked(False)
        u.burnRowsLineEdit.setText('%d:%d' % st['rows'])

    # ---- burn tests: trends over time (owner, 2026-11-21; F22a 3-4, P30) ----

    def burnOptions(self):
        o=dict(models=list(trendmod.MODELS),estimator=burnmod.DEFAULT_ESTIMATOR,time='clock',threshold=5.0,auto_peak=True,position_limit=False,
               errors='auto',rows_auto=True,axis='time',dose_unit='photons',beam_width='',fast=False,
               verdict_quantity='intensity',strip_relative=0.0)
        saved=self.prefs.get('burn') or {}
        o.update({k:v for k,v in saved.items() if k in o})
        o['estimator']=burnmod.canonical(o['estimator'])     # a name saved before 2026-11-27 ('template')
        if o['estimator']=='stretched' and not self.prefs.get('burn_estimator_2026_11_28'):
            o['estimator']=burnmod.DEFAULT_ESTIMATOR          # the old default, saved with other options: the new one (#143)
        return o

    def setupBurnTrends(self):
        """The burn dialog's Trends tab (the default): every quantity over
        time with constant, linear, exponential and double-exponential fits
        compared by AICc; the legacy plot moves to its own tab."""
        from PyQt5.QtWidgets import (QTabWidget, QWidget, QVBoxLayout, QHBoxLayout, QCheckBox, QComboBox,
                                     QDoubleSpinBox, QPushButton, QLabel, QLineEdit, QSplitter)
        u=self.uipdburn
        o=self.burnOptions()
        tabs=QTabWidget(u)
        tabs.setObjectName('burnTabWidget')
        self.styleTabBar(tabs)                  # #585: the window's tab look (initTabLook)
        u.layout().replaceWidget(u.plotWidget,tabs)
        page=QWidget()
        lay=QVBoxLayout(page)
        row=QHBoxLayout()
        u.burnModelBoxes={}
        for m in trendmod.MODELS:
            b=QCheckBox({'double exponential':'double exp.'}.get(m,m),page)
            b.setObjectName('burn%sCheckBox' % ''.join(w.capitalize() for w in m.split()))
            b.setChecked(m in o['models'])
            addendumtip.tip(b,'Fit the %s model to the trend.' % m,'burn.fit-%s' % m.replace(' ','-'))
            b.toggled.connect(self.burnOptionsChanged)
            row.addWidget(b)
            u.burnModelBoxes[m]=b
            setattr(u,b.objectName(),b)
        est=QComboBox(page)
        est.setObjectName('burnEstimatorComboBox')
        for k in burnmod.ESTIMATORS:
            est.addItem(burnmod.ESTIMATOR_NAMES.get(k,k),k)
        est.setCurrentIndex(max(0,est.findData(o['estimator'])))
        addendumtip.tip(est,'GID: how each frame\'s peak is measured in the peak window.','burn.estimator')
        est.currentIndexChanged.connect(self.burnOptionsChanged)
        tim=QComboBox(page)
        tim.setObjectName('burnTimeComboBox')
        tim.addItems(['clock','exposure'])
        tim.setCurrentText(o['time'])
        addendumtip.tip(tim,'The time axis of the burn: the clock, or the counting time accumulated.','burn.time')
        tim.currentIndexChanged.connect(self.burnOptionsChanged)
        err=QComboBox(page)
        err.setObjectName('burnErrorsComboBox')
        err.addItems(['auto','scatter','counting'])
        err.setCurrentText(o['errors'])
        addendumtip.tip(err,'What sets the size of the error bars in the trend fits.','burn.errors')
        err.currentIndexChanged.connect(self.burnOptionsChanged)
        thr=QDoubleSpinBox(page)
        thr.setObjectName('burnThresholdSpinBox')
        thr.setRange(0.5,50.0)
        thr.setDecimals(1)
        thr.setSuffix(' %')
        thr.setValue(float(o['threshold']))
        addendumtip.tip(thr,'The change that matters: the burn limit is the time until the signal changes by this much.',
                        'burn.threshold')
        thr.valueChanged.connect(self.burnOptionsChanged)
        poslim=QCheckBox('Position in limit',page)
        poslim.setObjectName('burnPositionLimitCheckBox')
        poslim.setChecked(bool(o['position_limit']))
        addendumtip.tip(poslim,'GID: let the position\'s change set the limit too.','burn.position-limit')
        poslim.toggled.connect(self.burnOptionsChanged)
        auto=QCheckBox('Auto peak',page)
        auto.setObjectName('burnAutoPeakCheckBox')
        auto.setChecked(bool(o['auto_peak']))
        addendumtip.tip(auto,'GID: measure the strongest peak of the mean frame, not a range you type.','burn.auto-peak')
        auto.toggled.connect(self.burnOptionsChanged)
        rauto=QCheckBox('Rows from frame',page)
        rauto.setObjectName('burnRowsAutoCheckBox')
        rauto.setChecked(bool(o['rows_auto']))
        addendumtip.tip(rauto,'GID: sum the detector rows where the mean frame has its signal.','burn.rows-auto')
        rauto.toggled.connect(self.burnOptionsChanged)
        rowsEdit=QLineEdit(page)
        rowsEdit.setObjectName('burnRowsLineEdit')
        rowsEdit.setPlaceholderText('all rows')
        rowsEdit.setFixedWidth(rowsEdit.fontMetrics().horizontalAdvance('0000:0000')+16)   # room for first:last
        rowsEdit.setEnabled(not rauto.isChecked())
        addendumtip.tip(rowsEdit,'GID: the detector rows summed, first:last.','burn.rows')
        rowsEdit.returnPressed.connect(self.burnTrends)
        run=QPushButton('Analyse',page)
        run.setObjectName('burnAnalysePushButton')
        run.setToolTip('Measure every selected frame and fit the trends again.')
        run.clicked.connect(self.burnTrends)
        save=QPushButton('Save',page)
        save.setObjectName('burnSavePushButton')
        addendumtip.tip(save,'Save the values over time and the trend table into this SPEC file\'s workbook.','burn.save')
        save.clicked.connect(self.saveBurnToWorkbook)
        export=QPushButton('Export',page)
        export.setObjectName('burnExportPushButton')
        addendumtip.tip(export,'Write the burn test on show as text files.','burn.export')
        export.clicked.connect(self.exportBurn)
        u.burnExportPushButton=export
        for w in (QLabel('Estimator',page),est,QLabel('Errors',page),err,QLabel('Time',page),tim,QLabel('Change',page),
                  thr,poslim,auto,rauto,rowsEdit,run,export,save):
            row.addWidget(w)
        row.addStretch(1)
        lay.addLayout(row)
        canvas=MplWidget(page)
        canvas.setObjectName('burnTrendPlotWidget')
        split=QSplitter(_QtNS.Vertical,page)             # #716: the trends above, the scatter against counting below
        split.setObjectName('burnTrendSplitter')
        split.addWidget(canvas)
        lower=QWidget()
        low=QVBoxLayout(lower)
        low.setContentsMargins(0,0,0,0)
        srow=QHBoxLayout()
        sq=QComboBox(lower)
        sq.setObjectName('burnScatterQuantityComboBox')
        addendumtip.tip(sq,'Whose scatter against its counting errors the panel below shows.','burn.scatter')
        sq.activated.connect(lambda *_: self.burnScatterChosen())
        srow.addWidget(QLabel('Scatter of',lower))
        srow.addWidget(sq)
        srow.addStretch(1)
        low.addLayout(srow)
        scatter=MplWidget(lower)
        scatter.setObjectName('burnScatterPlotWidget')
        addendumtip.tip(scatter,'Residuals of lines through every 6 frames, with the counting errors.','burn.scatter')
        low.addWidget(scatter)
        split.addWidget(lower)
        lay.addWidget(split)
        self.keepSplitter(split,[520,260],'Drag to share the height between the trends (above) and the scatter '
                                          'against counting (below); kept between sessions',least=80)
        u.burnScatterQuantityComboBox,u.burnScatterPlotWidget=sq,scatter
        res=QLabel(page)
        res.setObjectName('burnResultLabel')
        res.setWordWrap(True)
        lay.addWidget(res)
        lay.insertLayout(1,self.burnDoseRow(page,o))
        tabs.addTab(page,'Trends')
        tabs.addTab(u.plotWidget,'Legacy')
        addendumtip.tab_tip(tabs,u.plotWidget,'The program\'s original burn plots: raw counts against count time × '
                            'frame, one quantity at a time.','burn.tab-legacy')
        tabs.setTabVisible(1,bool(self.prefs.get('burn_legacy_tab',False)))   # behind the Reduction options (Q-BURN-4)
        def legacyTab():
            tabs.setTabVisible(1,True)
            tabs.setCurrentIndex(1)
        u.refPushButton.clicked.connect(legacyTab)
        u.gidComboBox.activated.connect(lambda i: i and legacyTab())
        u.burnTabWidget,u.burnEstimatorComboBox,u.burnTimeComboBox,u.burnErrorsComboBox=tabs,est,tim,err
        u.burnThresholdSpinBox,u.burnAutoPeakCheckBox,u.burnAnalysePushButton=thr,auto,run
        u.burnPositionLimitCheckBox=poslim
        u.burnRowsAutoCheckBox,u.burnRowsLineEdit=rauto,rowsEdit
        u.burnSavePushButton,u.burnTrendPlotWidget,u.burnResultLabel=save,canvas,res
        verdict=self.burnVerdictPage()
        tabs.addTab(verdict,'Dose or time')
        addendumtip.tab_tip(tabs,verdict,'Several burns at different absorbers: does the change follow the dose (beam '
                            'damage) or the clock (the sample changing by itself)?','burn.tab-dose-or-time')
        from burncompare import ModelComparePage      # #219 (owner, 2026-11-29: compare the models, no stress)
        cmp=ModelComparePage(tabs)
        self.keepSplitter(cmp.splitter,[600,400],'Drag to share the height between the models\' plots (above) and '
                                                 'their table (below); kept between sessions',least=80)
        cmp.chooseRequested=self.burnChooseModel
        k=tabs.addTab(cmp,'Compare models')
        addendumtip.tab_tip(tabs,cmp,'Every model fitted to each quantity side by side, with residuals, support, '
                            'chi2/dof and the change time each gives.','burn.tab-compare-models')
        u.burnComparePage=cmp
        from burnview import FrameFitsPage           # #302: how each frame was measured, not hidden
        frames=FrameFitsPage(tabs)
        k=tabs.addTab(frames,'Frame fits')
        addendumtip.tab_tip(tabs,frames,'Each frame\'s line cut and the burn test\'s fit of it, with the fitted '
                            'intensity, position and FWHM beside.','burn.tab-frame-fits')
        u.burnFramesPage=frames
        self.burnResult=None
        self.burnResults={}

    def burnOptionsChanged(self,*args):
        u=self.uipdburn
        o=dict(models=[m for m,b in u.burnModelBoxes.items() if b.isChecked()],
               estimator=str(u.burnEstimatorComboBox.currentData() or u.burnEstimatorComboBox.currentText()),
               time=str(u.burnTimeComboBox.currentText()),
               errors=str(u.burnErrorsComboBox.currentText()),
               threshold=float(u.burnThresholdSpinBox.value()),auto_peak=bool(u.burnAutoPeakCheckBox.isChecked()),
               position_limit=bool(u.burnPositionLimitCheckBox.isChecked()),
               rows_auto=bool(u.burnRowsAutoCheckBox.isChecked()),
               axis=str(u.burnAxisComboBox.currentData()),dose_unit=str(u.burnDoseUnitComboBox.currentData()),
               beam_width=str(u.burnBeamWidthLineEdit.text()).strip(),fast=bool(u.burnFastModeCheckBox.isChecked()),
               verdict_quantity=str(u.burnVerdictQuantityComboBox.currentData()),
               strip_relative=float(u.burnStripSpinBox.value()))
        u.burnRowsLineEdit.setEnabled(not o['rows_auto'])
        self.setPreference('burn',o)
        self.setPreference('burn_estimator_2026_11_28',True)   # from now on a saved 'stretched' is the user's choice
        self.burnTrends()

    def burnExperiment(self):
        """An lss_core Experiment of the open SPEC file as it is now (specExperiment)."""
        return self.specExperiment()

    def burnScans(self):
        """The burn scans of the selected frames, in order (F98: several at once)."""
        return sorted({int(self.pilScanNum[i]) for i in self.selectedPilFramesNums})

    def burnArguments(self,scan=None):
        """(scan, keywords) for Experiment.burn from the selection and the window's settings."""
        u=self.uipdburn
        o=self.burnOptions()
        scan=int(self.pilScanNum[self.selectedPilFramesNums[0]]) if scan is None else int(scan)
        kw=dict(points=[int(self.pilFrameNum[i]) for i in self.selectedPilFramesNums if int(self.pilScanNum[i])==scan],
                time=o['time'],models=tuple(o['models']),threshold=o['threshold']/100.0,estimator=o['estimator'])
        kw['monitor_doubt']=self.monitorDoubt()    # #621: the monitor rule, run and written into the recipe
        if o['axis']=='dose':                      # F98: the trends against the dose
            kw['axis']='dose'
        if o['dose_unit']!='photons':
            kw['dose_unit']=o['dose_unit']
        beam=self.burnBeam(scan)
        if beam is not None:
            kw['beam_mm']=beam
        if o['fast']:
            kw['shutter']='open'
        if o['position_limit']:
            kw['limit']=('intensity','fwhm','centre')
        if o['errors']!='auto':
            kw['trend_errors']={'counting':'given'}.get(o['errors'],o['errors'])
        if o['estimator']=='fit':
            kw['fit']=dataclasses.replace(self.peakFitOptions,n_peaks=1)
        if not o['auto_peak']:
            lo,hi=(float(v) for v in str(u.rangeLineEdit.text()).split(':'))
            kw['qxy_range']=(lo,hi)
        if not o['rows_auto']:                     # Q-BURN-6: typed rows, or all of them; the default is 'mean'
            t=str(u.burnRowsLineEdit.text()).strip()
            v=[int(float(x)) for x in t.split(':')] if t else None
            if v is not None and len(v)!=2:
                raise ValueError('rows are typed first:last')
            kw['rows']=(min(v),max(v)) if v else None
        kw['slit']=tuple(int(v) for v in str(self.ui.refSlitLineEdit.text()).split(','))
        kw['bg_offset']=float(self.ui.refBGOffLineEdit.text())
        kw['direction']=str(self.ui.refBGDirComboBox.currentText())
        if self.ui.pilSpecCheckBox.checkState()==0:
            t=str(self.ui.pilDBPosLineEdit.text()).split(',')
            kw['db_pos']=(float(t[0]),float(t[-1]))
        if int(self.ui.pilBPCiteSpinBox.value())!=0:
            kw['bad_pixel_iterations']=int(self.ui.pilBPCiteSpinBox.value())
            kw['bad_pixel_factor']=int(self.ui.pilBPCfacSpinBox.value())
        return scan,kw

    def burnTrends(self):
        """Measure the selected burn frames and fit their trends (lss_core.burn)."""
        u=getattr(self,'uipdburn',None)
        if u is None or not hasattr(u,'burnResultLabel'):
            return
        if self.det!='Pilatus' or len(self.selectedPilFramesNums)==0 or not getattr(self,'specFileName',None):
            u.burnResultLabel.setText('Select the Pilatus frames of a burn scan first.')
            return
        scans=self.burnScans()
        self.burnBeamNotes={}
        try:
            allkw={n:self.burnArguments(n)[1] for n in scans}
        except (ValueError,IndexError) as e:
            u.burnResultLabel.setText('Not analysed: the settings could not be read (%s).' % e)
            return
        if not allkw[scans[0]]['models']:
            u.burnResultLabel.setText('Tick at least one model.')
            return
        if getattr(self,'_burnRunning',False):        # a setting changed while measuring: start again (#302)
            self._burnRestart=True
            return
        results,failed={},[]
        self._burnRunning,self._burnRestart=True,False
        try:
            for n in scans:
                try:
                    results[n]=self.burnExperiment().burn(n,errors=self.errorModel,progress=self.burnLiveProgress(u,n),
                                                          **allkw[n])
                except BurnRestart:
                    raise
                except (ValueError,KeyError,OSError) as e:
                    failed.append('scan %d: %s' % (n,e))
                    self.log.info('burn test of scan %d not analysed: %s',n,e)
        except BurnRestart:
            self._burnRunning=False
            if getattr(self,'uipdburn',None) is u:
                QTimer.singleShot(0,self.burnTrends)
            return
        except progressmod.Cancelled:                 # #398: Cancel in the status bar
            u.burnResultLabel.setText('Cancelled.')
            return
        finally:
            self._burnRunning=False
            self.finishProgress(getattr(self,'burnProgress',None))
        if not results:
            self.burnResult,self.burnResults=None,{}
            u.burnResultLabel.setText('Not analysed: %s' % '; '.join(failed))
            u.burnResultLabel.setToolTip('')
            self.burnVerdict()
            return
        self.burnResults,self.burnKeywords,self.burnFailed=results,allkw,failed
        for n in sorted(results):                     # #621: the frames the monitor rule left out, and why
            self.monitorDoubtNotes('Burn test S# %d' % n,getattr(results[n],'doubt',None),once=True)
        shown=getattr(self,'burnShownScan',None)
        shown=shown if shown in results else min(results)
        box=u.burnScanComboBox
        box.blockSignals(True)
        box.clear()
        for n in results:
            box.addItem('S# %d' % n,n)
        box.setCurrentIndex(box.findData(shown))
        box.blockSignals(False)
        box.setVisible(len(results)>1)
        self.burnShowScan(shown)
        self.burnVerdict()

    def burnLiveProgress(self,u,scan):
        """#302 (the owner: "show the graph and draw the points as the fits come in"): Experiment.burn's progress
        callback, drawing the panels at once, each frame's values as its fit comes in, each quantity's best model
        as its trends are done; the window is redrawn and its events handled at most every 150 ms. A changed
        setting (or a new page) stops the run, which starts again."""
        import burnview
        import time as _time
        canvas=u.burnTrendPlotWidget.canvas
        live=burnview.LiveTrends(canvas.fig,fontsize=mpl.rcParams['font.size'])
        self.burnLive=live
        if getattr(u,'burnScatterPlotWidget',None) is not None:     # #716: drawn when the trends are done
            u.burnScatterPlotWidget.canvas.fig.clf()
            u.burnScatterPlotWidget.canvas.draw_idle()
        last=[0.0]
        self.finishProgress(getattr(self,'burnProgress',None))
        prog=self.burnProgress=self.startProgress('Burn test S# %d' % scan)     # #398: frames fitted, in the status bar

        def draw(force=False):
            now=_time.monotonic()
            if force or now-last[0]>=0.15:
                last[0]=now
                try:
                    import warnings
                    with warnings.catch_warnings():
                        warnings.filterwarnings('ignore',message='constrained_layout not applied')
                        canvas.draw()
                except Exception:
                    self.log.exception('live burn drawing')
                QApplication.processEvents()

        def progress(stage,*a):
            if self._burnRestart or getattr(self,'uipdburn',None) is not u:
                raise BurnRestart()
            prog.check()                  # Cancelled when the user pressed Cancel in the status bar
            try:
                if stage=='start':
                    live.start(a[0],'%s S# %d' % (os.path.basename(self.specFileName),scan))
                    draw(True)
                elif stage=='fit':
                    prog.update(done=a[0]+1,total=a[1],text='frame %d of %d' % (a[0]+1,a[1]))
                    live.points(a[2])
                    draw(a[0]==a[1]-1)
                elif stage=='values':
                    live.points(a[0].values)
                    draw(True)
                elif stage=='trend':
                    live.trend(a[0],a[1])
                    draw()
            except BurnRestart:
                raise
            except Exception:
                self.log.exception('live burn drawing')
            if self._burnRestart:
                raise BurnRestart()
        return progress

    def burnShowScan(self,scan=None):
        """Draw the trends of one of the analysed burns (the chooser's, when several)."""
        u=self.uipdburn
        if scan is None:
            scan=u.burnScanComboBox.currentData()
        res=self.burnResults.get(scan)
        if res is None:
            return
        kw=self.burnKeywords[scan]
        self.burnResult,self.burnShownScan=res,scan
        self.plotBurnTrends(res)
        if getattr(u,'burnComparePage',None) is not None:
            u.burnComparePage.show_result(res)
        if getattr(u,'burnFramesPage',None) is not None:      # #302: every frame's fit, one by one
            u.burnFramesPage.set_result(res)
        if 'rows' not in kw and res.rows is not None:      # the rows found in the mean frame (Q-BURN-6)
            u.burnRowsLineEdit.setText('%d:%d' % tuple(res.rows))
        u.Label.setText('Burn test for Scan #%d' % scan if len(self.burnResults)==1 else
                        'Burn tests of scans %s (trends of S# %d)' % (listText(sorted(self.burnResults)),scan))
        failed=getattr(self,'burnFailed',[])
        note=getattr(self,'burnBeamNotes',{}).get(scan)
        u.burnResultLabel.setText(self.burnShortText(res)+('; not analysed: %s' % '; '.join(failed) if failed else '')
                                  +('; dose in photons, not per mm² (no beam height)' if note else ''))
        u.burnResultLabel.setToolTip(self.burnLongText(res)+('\nThe dose is in photons, not per mm²: %s. Type the '
                                     'beam height to get it per mm².' % note if note else ''))
        self.burnShowHeight(scan)
        self.burnShowDose(scan,kw)
        self.burnScript=burnmod.script(scan,kw,[f.index for f in self.burnExperiment().frames([scan])],
                                       script_kw(self.errorModel),res.choices())

    def burnChooseModel(self,quantity,model):
        """#219: use ``model`` for ``quantity``'s change time and limit ('' : back to the best supported), then
        redraw the burn on show (the Trends tab draws that model thick)."""
        res=getattr(self,'burnResult',None)
        if res is None:
            return
        try:
            res.choose(quantity,model or None)
        except ValueError as e:
            self.notify('Burn test: %s' % e,title='Burn test')
            return
        self.notify('Burn test S# %d: %s now uses %s.' % (res.scan,quantity,model or 'the best-supported model'),
                    title='Burn test',level='info')
        self.burnShowScan(res.scan)

    # ---- F98 (owner Q-BURN-2, Q-BURN-5; cores lss_core.dose and lss_core.reciprocity) ----

    def burnDoseRow(self,page,o):
        """The Trends tab's second row: the axis (time or dose), the dose's
        unit, the beam's size, fast mode; the burn on show when several."""
        from PyQt5.QtWidgets import QHBoxLayout, QComboBox, QLineEdit, QCheckBox, QLabel
        u=self.uipdburn
        row=QHBoxLayout()
        scan=QComboBox(page)
        scan.setObjectName('burnScanComboBox')
        scan.setToolTip('Several burns are selected: whose trends are drawn here. All of them are analysed; the Dose '
                        'or time tab compares them; Save stores the one on show')
        scan.setVisible(False)
        scan.currentIndexChanged.connect(lambda *_: self.burnShowScan())
        axis=QComboBox(page)
        axis.setObjectName('burnAxisComboBox')
        for text,key in (('time','time'),('dose','dose')):
            axis.addItem(text,key)
        axis.setCurrentIndex(max(0,axis.findData(o['axis'])))
        addendumtip.tip(axis,'What the trends are fitted against: time or dose.','burn.axis')
        unit=QComboBox(page)
        unit.setObjectName('burnDoseUnitComboBox')
        for text,key in (('photons','photons'),('Monc counts','monitor')):
            unit.addItem(text,key)
        unit.setCurrentIndex(max(0,unit.findData(o['dose_unit'])))
        addendumtip.tip(unit,'The dose in photons, or in monitor counts.','burn.dose-unit')
        width=QLineEdit(o['beam_width'],page)
        width.setObjectName('burnBeamWidthLineEdit')
        width.setPlaceholderText('width')
        width.setFixedWidth(width.fontMetrics().horizontalAdvance('0.000 mm')+16)
        addendumtip.tip(width,'The beam\'s width at the sample (mm), for the dose per mm².','burn.beam-width')
        height=QLineEdit(page)
        height.setObjectName('burnBeamHeightLineEdit')
        height.setFixedWidth(width.width())
        addendumtip.tip(height,self.BURN_HEIGHT_TIP,'burn.beam-height')
        fast=QCheckBox('Fast mode',page)
        fast.setObjectName('burnFastModeCheckBox')
        fast.setChecked(bool(o['fast']))
        addendumtip.tip(fast,'The shutter stays open between frames, so the dose counts the wall time.','burn.fast-mode')
        axis.currentIndexChanged.connect(self.burnOptionsChanged)
        unit.currentIndexChanged.connect(self.burnOptionsChanged)
        width.returnPressed.connect(self.burnOptionsChanged)
        height.returnPressed.connect(self.burnTrends)
        fast.toggled.connect(self.burnOptionsChanged)
        summary=QLabel('',page)
        summary.setObjectName('burnDoseSummaryLabel')
        addendumtip.tip(summary,'The dose of the burn on show: the peak and the average.','burn.dose-summary')
        for w in (scan,QLabel('Axis',page),axis,QLabel('Dose in',page),unit,QLabel('Beam (mm)',page),width,
                  QLabel('×',page),height,fast,summary):
            row.addWidget(w)
        row.addStretch(1)
        u.burnDoseSummaryLabel=summary
        u.burnScanComboBox,u.burnAxisComboBox,u.burnDoseUnitComboBox=scan,axis,unit
        u.burnBeamWidthLineEdit,u.burnBeamHeightLineEdit,u.burnFastModeCheckBox=width,height,fast
        return row

    BURN_HEIGHT_TIP='The beam\'s height at the sample (mm).'

    def burnVerdictPage(self):
        """The Dose or time tab: each burn's quantity against time and against
        the dose, and F76's verdict (lss_core.reciprocity.dose_or_time)."""
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QDoubleSpinBox, QLabel
        u=self.uipdburn
        o=self.burnOptions()
        page=QWidget()
        lay=QVBoxLayout(page)
        row=QHBoxLayout()
        q=QComboBox(page)
        q.setObjectName('burnVerdictQuantityComboBox')
        for key in ('intensity','fwhm','centre'):
            q.addItem(burnmod.LABELS.get(key,key),key)
        q.setCurrentIndex(max(0,q.findData(o['verdict_quantity'])))
        addendumtip.tip(q,'The quantity whose drift rate is compared across the burns.','burn.verdict-quantity')
        rho=QDoubleSpinBox(page)
        rho.setObjectName('burnStripSpinBox')
        rho.setRange(0.0,100.0)
        rho.setDecimals(0)
        rho.setSuffix(' %')
        rho.setValue(100*float(o['strip_relative']))
        addendumtip.tip(rho,'How much the rate differs between two strips of one sample at one flux, beyond counting.',
                        'burn.strip-scatter')
        q.currentIndexChanged.connect(self.burnVerdictOptionsChanged)
        rho.valueChanged.connect(self.burnVerdictOptionsChanged)
        for w in (QLabel('Compare',page),q,QLabel('Strip scatter',page),rho):
            row.addWidget(w)
        row.addStretch(1)
        lay.addLayout(row)
        canvas=MplWidget(page)
        canvas.setObjectName('burnVerdictPlotWidget')
        lay.addWidget(canvas)
        lab=QLabel(page)
        lab.setObjectName('burnVerdictLabel')
        lab.setWordWrap(True)
        lay.addWidget(lab)
        u.burnVerdictQuantityComboBox,u.burnStripSpinBox,u.burnVerdictPlotWidget,u.burnVerdictLabel=q,rho,canvas,lab
        return page

    def burnVerdictOptionsChanged(self,*args):
        o=self.burnOptions()
        u=self.uipdburn
        o.update(verdict_quantity=str(u.burnVerdictQuantityComboBox.currentData()),
                 strip_relative=float(u.burnStripSpinBox.value())/100.0)
        self.setPreference('burn',o)
        self.burnVerdict()

    def burnBeam(self,scan):
        """(width, height) in mm for a dose per mm²; None when the height is not known (no height scan with the
        burn's S1 gap and none typed): the burn is then analysed all the same, with the dose in photons rather than
        per mm² and the reason in burnBeamNotes (2026-11-26: a missing height refused every burn without such a
        scan, NX 14 and 15 among them). A typed size that is not positive raises."""
        u=self.uipdburn
        w=str(u.burnBeamWidthLineEdit.text()).strip()
        width=float(w) if w else self.burnAutoWidth().width_mm
        h=str(u.burnBeamHeightLineEdit.text()).strip()
        if h:
            height=float(h)
        else:
            bh=self.burnAutoHeight(scan)
            if bh.height_mm is None:
                if not hasattr(self,'burnBeamNotes'):
                    self.burnBeamNotes={}
                self.burnBeamNotes[scan]=bh.note
                return None
            height=bh.height_mm
        if width is None or not width>0 or not height>0:
            raise ValueError('the beam size must be positive')
        return (float(width),float(height))

    def burnAutoWidth(self):
        """exp.beam_width() (F109): from the file's S1 horizontal slit scans, else the owner's 1 mm."""
        exp=self.burnExperiment()
        cache=getattr(self,'_burnWidth',None)
        if cache is None or cache[0] is not exp:
            cache=self._burnWidth=(exp,exp.beam_width())
        return cache[1]

    def burnAutoHeight(self,scan):
        """exp.beam_height(near=scan), kept while the SPEC file is unchanged."""
        exp=self.burnExperiment()
        cache=getattr(self,'_burnHeights',None)
        if cache is None or cache[0] is not exp:
            cache=self._burnHeights=(exp,{})
        if scan not in cache[1]:
            cache[1][scan]=exp.beam_height(near=scan)
        return cache[1][scan]

    def burnShowDose(self,scan,kw):
        """The width field's automatic value, and the dose summary of the burn on show (F109)."""
        from lss_core import dose as dosemod
        u=self.uipdburn
        try:
            bw=self.burnAutoWidth()
            u.burnBeamWidthLineEdit.setPlaceholderText('%.3g' % bw.width_mm)
            addendumtip.tip(u.burnBeamWidthLineEdit,u.burnBeamWidthLineEdit.toolTip().split('\n')[0]+
                            '\nNow: %.3g mm (%s). %s' % (bw.width_mm,bw.source,bw.note),'burn.beam-width')
        except (ValueError,KeyError,OSError) as e:
            self.log.info('beam width: %s',e)
        try:
            r=self.burnExperiment().dose_summary(scan,points=kw.get('points'),beam_mm=kw.get('beam_mm'),
                                                 unit=kw.get('dose_unit','photons'),shutter=kw.get('shutter','closed'))
            u.burnDoseSummaryLabel.setText('Dose: %s' % r.text().split(';')[0])
            addendumtip.tip(u.burnDoseSummaryLabel,u.burnDoseSummaryLabel.toolTip().split('\n')[0]+'\n'+r.text()+'\n'+
                            '\n'.join(r.notes),'burn.dose-summary')
        except (dosemod.DoseError,ValueError,KeyError,OSError) as e:
            u.burnDoseSummaryLabel.setText('Dose: not known')
            addendumtip.tip(u.burnDoseSummaryLabel,u.burnDoseSummaryLabel.toolTip().split('\n')[0]+'\n'+str(e),
                            'burn.dose-summary')

    def burnShowHeight(self,scan):
        u=self.uipdburn
        try:
            bh=self.burnAutoHeight(scan)
        except (ValueError,KeyError,OSError) as e:
            u.burnBeamHeightLineEdit.setPlaceholderText('height')
            self.log.info('beam height near scan %d: %s',scan,e)
            return
        if bh.height_mm is not None:
            u.burnBeamHeightLineEdit.setPlaceholderText('%.3g' % bh.height_mm)
        addendumtip.tip(u.burnBeamHeightLineEdit,'%s\nNear S# %d: %s mm, %s%s. %s' % (self.BURN_HEIGHT_TIP,scan,
            '%.3g' % bh.height_mm if bh.height_mm is not None else 'not known',bh.source or 'no source',
            ' (±%.0f %%)' % (100*bh.uncertainty_rel) if bh.uncertainty_rel else '',bh.note),'burn.beam-height')

    def burnVerdict(self):
        """F76's question in the window: across the selected burns, does the
        drift rate follow the flux (dose: beam damage) or not (time: the
        sample changing by itself)? lss_core.reciprocity.dose_or_time."""
        from lss_core import reciprocity
        u=getattr(self,'uipdburn',None)
        if u is None or not hasattr(u,'burnVerdictLabel'):
            return
        results=getattr(self,'burnResults',{}) or {}
        o=self.burnOptions()
        q=str(u.burnVerdictQuantityComboBox.currentData() or 'intensity')
        fig=u.burnVerdictPlotWidget.canvas.fig
        fig.clf()
        self.burnVerdictResult=None
        text,tip='',''
        if len(results)<2:
            text=('Select the frames of two or more burns of one kind of sample at different absorbers (fluxes) to '
                  'tell beam damage (the change follows the dose) from a sample changing by itself (it follows the '
                  'clock); F76.')
        else:
            res=list(results.values())
            missing=[r.scan for r in res if q not in r.values]
            units={r.dose_unit for r in res}
            if missing:
                text='Not compared: scan%s %s %s no %s.' % ('s' if len(missing)>1 else '',listText(missing),
                                                            'have' if len(missing)>1 else 'has',burnmod.LABELS.get(q,q).lower())
            elif len(units)>1:
                text='Not compared: the burns\' doses are in different units (%s).' % ', '.join(sorted(map(str,units)))
            else:
                try:
                    burns=[reciprocity.from_result(r,q) for r in res]
                    v=reciprocity.dose_or_time(burns,strip_relative=float(u.burnStripSpinBox.value())/100.0)
                except (ValueError,KeyError,ZeroDivisionError) as e:
                    text='Not compared: %s.' % e
                else:
                    self.burnVerdictResult=v
                    head={'dose':'Dose: the change follows the dose (beam damage)',
                          'time':'Time: the change follows the clock (the sample changing by itself)',
                          'cannot tell':'Cannot tell dose from time with these burns',
                          'neither':'Neither the dose nor time alone',
                          'no change':'No change to compare','opposite signs':'Opposite signs: no single law'}
                    text=head.get(v.verdict,v.verdict)
                    if v.beta==v.beta:
                        text+='; β = %.2f [%.2f, %.2f], weight of the dose %.2f' % (v.beta,v.beta_ci[0],v.beta_ci[1],
                                                                                v.weight_dose)
                    tip='%s\nβ = 1 is the dose, β = 0 time (rate ∝ flux^β). Rates (per s):\n%s' % (v.summary(),
                        '\n'.join('  %s: flux %.3g, rate %.3g ± %.2g' % r for r in v.rates))
            self.burnVerdictPlot(fig,res,q)
        u.burnVerdictLabel.setText(text)
        u.burnVerdictLabel.setToolTip(tip)
        u.burnVerdictPlotWidget.canvas.draw()

    def burnVerdictPlot(self,fig,res,q):
        """Each burn's quantity, relative to its first frame (the position: its
        change), against time and against the dose."""
        from lss_core import reciprocity
        rel=reciprocity.RELATIVE.get(q,True)
        at,ad=fig.add_subplot(121),fig.add_subplot(122)
        for k,r in enumerate(res):
            if q not in r.values:
                continue
            y=np.asarray(r.values[q][0],float)
            y=y/y[0] if rel and y[0] else y-y[0]
            lab='S# %d' % r.scan
            V.points(at,np.asarray(r.t,float),y,None,k=k,joined=True,label=lab)     # views.plot: one colour per burn, by order
            if r.dose is not None:
                V.points(ad,np.asarray(r.dose,float),y,None,k=k,joined=True,label=lab)
        ylab='%s / first frame' % burnmod.LABELS.get(q,q) if rel else '%s change' % burnmod.LABELS.get(q,q)
        at.set_xlabel('time (s)')
        at.set_ylabel(ylab)
        ad.set_xlabel('dose (%s)' % (res[0].dose_unit or ''))
        at.set_title('against time',fontsize='small')
        ad.set_title('against the dose',fontsize='small')
        for t in V.legend(at).get_texts():
            t.set_fontsize('small')
        try:
            fig.tight_layout()
        except Exception:
            pass

    def burnShortText(self,res):
        parts=[]
        for q,c in res.trends.items():
            if c.stable is None:
                parts.append('%s: best %s' % (burnmod.LABELS[q],c.best))
            else:
                parts.append('%s: %s' % (burnmod.LABELS[q],'stable' if c.stable else 'changing'))
        comp=getattr(res,'companion',None)
        if comp:          # #143: the other reading, when its verdict differs
            head,other=burnmod.verdicts(res.trends),burnmod.verdicts(comp['trends'])
            differ=[q for q in ('intensity','fwhm') if q in head and q in other and head[q]!=other[q]]
            if differ:
                parts.append('%s reads %s' % (burnmod.ESTIMATOR_NAMES.get(comp['estimator'],comp['estimator']),
                             ', '.join('%s %s' % (burnmod.LABELS[q].lower(),other[q]) for q in differ)))
        t,q=res.safe_time()
        if q:
            ch=res.limit_trends()[q].change
            parts.append('%.0f %% change in ≥ %.3g %s (%s, %.0f %% confidence%s%s)' % (
                100*res.threshold,t,res.x_unit(),burnmod.LABELS[q].lower(),100*ch.confidence,
                ', extrapolated' if ch.extrapolated else '',
                ', %s reading' % res.limit_from() if res.limit_trends() is not res.trends else ''))
        elif res.trends and not res.limit_judged():
            parts.append('no limit: no trend fitted')
        elif res.trends:
            parts.append('no %.0f %% change within the horizon' % (100*res.threshold))
        return '; '.join(parts)

    def burnLongText(self,res):
        lines=[res.summary(),'']
        for q,c in res.trends.items():
            lines.append('%s (%s):' % (burnmod.LABELS[q],c.criterion))
            for f in c.ranked():
                lines.append('  %s  Δ %.1f  weight %.2f  %s' % (f.model,f.delta,f.weight,f.describe()))
        lines+=['']+res.notes
        if res.kind=='gid' and res.reference is not None:
            r=res.reference
            lines.append('peak window Qxy %.4f–%.4f; mean profile: centroid %.4f, FWHM %.4f; estimator %s'
                         % (res.window[0],res.window[1],r['centre'],r['fwhm'],r['estimator']))
        lines.append('A position change can also be the sample height drifting (pinhole geometry), not damage.'
                     if res.kind=='gid' else '')
        return '\n'.join(l for l in lines if l is not None)

    def plotBurnTrends(self,res):
        """Each quantity on its own panel, its right axis in percent, the
        summary to the right (owner, 2026-11-21; lss_core.burn.plot)."""
        canvas=self.uipdburn.burnTrendPlotWidget.canvas
        burnmod.plot(res,canvas.fig,'%s S# %d' % (os.path.basename(self.specFileName),res.scan),
                     residuals=self.fitResidualsShown(),     # F74
                     fontsize=mpl.rcParams['font.size'])     # owner, 2026-11-26: the tabs' size at least
        # F111: the margins from the text at the canvas's size, recomputed at every draw (resizing too); #302 (the
        # owner, 2026-11-30): little white space between the stacked panels
        import burnview
        burnview.tight_stack(canvas.fig)
        burnview.wrap_labels(canvas.fig)
        burnview.free_text(canvas.fig)
        import warnings
        with warnings.catch_warnings():   # a canvas not laid out yet is too small for the layout: it is redone on show
            warnings.filterwarnings('ignore',message='constrained_layout not applied')
            canvas.draw()
        self.plotBurnScatter(res)

    def plotBurnScatter(self,res):
        """#716: the Trends tab's lower panel, the chosen quantity's residuals from sliding 6-frame lines with their
        counting errors (burnview.draw_scatter). The choice is kept (preference 'burn_scatter_quantity'); a burn
        without it shows its first quantity."""
        import burnview
        u=self.uipdburn
        box=getattr(u,'burnScatterQuantityComboBox',None)
        if box is None:
            return
        qs=burnview.scatter_quantities(res)
        want=self.prefs.get('burn_scatter_quantity') or 'intensity'
        box.blockSignals(True)
        box.clear()
        for q in qs:
            box.addItem(burnmod.LABELS.get(q,q),q)
        box.setCurrentIndex(max(0,box.findData(want)))
        box.blockSignals(False)
        canvas=u.burnScatterPlotWidget.canvas
        try:
            burnview.draw_scatter(canvas.fig,res,box.currentData(),fontsize=mpl.rcParams['font.size'])
        except ValueError as e:                       # too few frames for a line: said on the panel, not raised
            canvas.fig.clf()
            canvas.fig.text(0.5,0.5,'No scatter: %s' % e,ha='center',va='center')
        import warnings
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='constrained_layout not applied')
            try:
                canvas.fig.set_layout_engine('constrained')
            except Exception:
                pass
            canvas.draw()

    def burnScatterChosen(self):
        """The 'Scatter of' choice: kept, and the panel redrawn for the burn on show."""
        q=self.uipdburn.burnScatterQuantityComboBox.currentData()
        if q:
            self.setPreference('burn_scatter_quantity',str(q))
        res=getattr(self,'burnResult',None)
        if res is not None:
            self.plotBurnScatter(res)

    def exportBurn(self):
        """The burn test on show as two text files (F95 B9)."""
        res=getattr(self,'burnResult',None)
        if res is None:
            self.notify('Analyse a burn test first.',title='Burn test')
            return
        base=os.path.join(self.directory,'%s_S%d' % (os.path.basename(self.specFileName),res.scan))
        name=QFileDialog.getSaveFileName(caption='Export the burn test (the name gets _burn.txt, _burn_trends.txt)',
                                         directory=base)[0]
        if not name:
            return
        name=self.exportStem(name,('_burn_trends.txt','_burn.txt'))
        cols,arr=res.data()
        head='%s S# %d, %s burn; %s\n%s' % (os.path.basename(self.specFileName),res.scan,res.kind,
                                            '; '.join(res.notes) or 'no notes','\t'.join(cols))
        np.savetxt(name+'_burn.txt',arr,fmt='%.6g',delimiter='\t',header=head)
        rows=res.table()
        keys=[]
        for r in rows:
            keys+=[k for k in r if k not in keys]
        with open(name+'_burn_trends.txt','w') as f:
            f.write('# %s S# %d: the trend fits (one row per quantity and model)\n' % (os.path.basename(self.specFileName),res.scan))
            f.write('\t'.join(keys)+'\n')
            for r in rows:
                f.write('\t'.join('' if r.get(k) is None else ('%.6g' % r[k] if isinstance(r.get(k),float) else str(r[k]))
                                  for k in keys)+'\n')
        self.notify('Exported %s_burn.txt and %s_burn_trends.txt.' % (os.path.basename(name),os.path.basename(name)),
                    title='Burn test',level='info')

    def saveBurnToWorkbook(self):
        res=getattr(self,'burnResult',None)
        if res is None:
            self.saveNotice('Analyse a burn test first.')
            return
        cols,arr=res.data()
        o=self.burnOptions()
        ids=self.saveToWorkbook('burn test',auto=getattr(self,'autoSaving',False),items=[dict(scans=[res.scan],data=arr,columns=cols,
                                                  label=res.kind,settings=dict(o,window=res.window,notes=res.notes),
                                                  trends=list(res.trends.items()),time_axis=res.time,
                                                  recipe=getattr(self,'burnScript','') or '')])
        if ids and getattr(self,'burnScript',None) and not getattr(self,'autoSaving',False):
            self.scriptLine(self.burnScript)
        
    def expdecay(self, x, a,b):  #define exponential decay
        return a*np.exp(-x/b)
        
        
    def burnFramesGone(self):
        """The burn-test dialog stays open while the selection changes: True
        (and a message) when no frames are selected any more."""
        if self.det!='Pilatus' or len(self.selectedPilFramesNums)==0 or len(getattr(self,'pilSelected_Dth',[]))==0:
            self.messageBox('Please select the Pilatus images of a burn test scan first!')
            return True
        return False

    def pilRefBurn(self):
        if self.burnFramesGone():
            return
        if self.pilSelected_Dth[0] > 0.001:
            self.messageBox('Warning: It it not a REF burn test. Please use GID burn test button!')
        else:
            self.uipdburn.plotWidget.canvas.ax.clear()
            self.uipdburn.plotWidget.canvas.ax.set_xlabel('Time (sec.)')
            self.uipdburn.plotWidget.canvas.ax.set_ylabel('Intensity')
            ctime=float(self.scanlines[self.scanRow(self.selectedScanNums[0])].split(' ')[-1])  #get the counting time
            scan=self.scanlines[self.scanRow(self.selectedScanNums[0])].split(' ')[1] #get scan number
            self.uipdburn.Label.setText('Burn test for Scan #'+scan)
            slitx=int(self.ui.refSlitLineEdit.text().split(',')[0]) #get the size of ROI
            slity=int(self.ui.refSlitLineEdit.text().split(',')[1])
            self.slit=[slitx,slity]        
            self.dir=str(self.ui.refBGDirComboBox.currentText()) #get the background offset direction
            bg=float(self.ui.refBGOffLineEdit.text())  #get the background offset
            data=[]
            for i in self.selectedPilFramesNums:
                cenx=self.pilatus.NCOLS-self.pilX[i]-1 #image was flipped left to right
                ceny=self.pilY[i]
                cenx,ceny=self.pilatus.peakLocate(self.pilData[i],self.pilErrorData[i],cen=[cenx,ceny],mon=self.pilMonc[i])
                if self.dir=='H':
                    self.bg=bg*self.pil_Dist[i]*np.pi/180/self.pilatus.pix_size/slitx
                else:
                    self.bg=bg*self.pil_Dist[i]*np.pi/180/self.pilatus.pix_size/slity
                self.pilatus.sumROI(slit=self.slit,cen=[cenx,ceny],dir=self.dir,bg=self.bg)
                net,neterr=self.pilatus.netROI()
                data.append([ctime*i,net,neterr])
            data=np.array(data)
            x=data[:,0]
            y=data[:,1]
            yerr=data[:,2]
            try:
                pfit,pcov=curve_fit(self.expdecay,x,y,p0=[y[0],(x[-1]-x[0])/np.log(y[0]/y[-1])],sigma=yerr,maxfev=5000)
                tauerr=int(pcov[1][1]**0.5)
                tau=int(pfit[1])
                V.points(self.uipdburn.plotWidget.canvas.ax,x,y,yerr,joined=True)
                V.fit_line(self.uipdburn.plotWidget.canvas.ax,x,self.expdecay(x,pfit[0],pfit[1]),colour_='r',ls='--',label=r'$\tau$'+' = '+str(format(tau,'.1e'))+' ('+str(format(tauerr,'.1e'))+') sec.')
                V.legend(self.uipdburn.plotWidget.canvas.ax,loc=1)
                self.uipdburn.plotWidget.canvas.ax.set_xlim(x[0],x[-1])
                self.uipdburn.plotWidget.canvas.ax.set_title('File: '+self.specFileName+' S# '+listText(np.sort(self.selectedScanNums)))
                self.uipdburn.plotWidget.canvas.draw()
                self.command='REF Burn, scan='+str(self.selectedScanNums)
            except:
                self.messageBox('Warning: It seems there is not enough data points for burn test fitting (min: 3 points)!')
                return
            
    def pilGidBurn(self):
        if self.uipdburn.gidComboBox.currentIndex()==0:
            return
        elif self.burnFramesGone():
            return
        else:
            if self.pilSelected_Dth[0]==0:
                self.messageBox('Warning: It is not a GID burn test. Please click REF burn test button!')
            else:
                try:
                    ctime=float(self.scanlines[self.scanRow(self.selectedScanNums[0])].split(' ')[-1])  #get the counting time
                    scan=self.scanlines[self.scanRow(self.selectedScanNums[0])].split(' ')[1] #get scan number
                    self.uipdburn.Label.setText('Burn test for Scan #'+scan)
                    ini=float(self.uipdburn.rangeLineEdit.text().split(':')[0]) #get the  ini qz value from lineedit
                    fin=float(self.uipdburn.rangeLineEdit.text().split(':')[1]) #get the final qz value from lineedit
                    cen=self.pilatus.NCOLS-self.pilSelectedX[0]-1
                    ini=max(int((2.0*np.arcsin(ini*self.pilSelected_Wavelength[0]/4.0/np.pi)-self.pilSelected_Dth[0])*self.pilSelected_PDist[0]/self.pilatus.pix_size)+cen,0) # conver it to pixel and check with the boundary
                    fin=min(int((2.0*np.arcsin(fin*self.pilSelected_Wavelength[0]/4.0/np.pi)-self.pilSelected_Dth[0])*self.pilSelected_PDist[0]/self.pilatus.pix_size)+cen,self.pilatus.NCOLS-1)
                    row=np.arange(self.pilatus.NROWS)
                    col=np.arange(ini,fin+1)
                    col,row=np.meshgrid(col,row)
                    data=[]
                    self.uipdburn.plotWidget.canvas.ax.clear()
                    self.uipdburn.plotWidget.canvas.ax.set_xlabel('Time (sec.)')
                    for i in self.selectedPilFramesNums:
                        self.pilatus.plotVint(self.pilData[i],self.pilErrorData[i],hroi=[ini,fin])
                        datai=self.pilatus.vintData
                        meanleft=np.mean(datai[0:3,1])  #pass a straight line bewteen first and last three points in the selected range, then subtracte it from the data, keep the errorbar unchange
                        meanright=np.mean(datai[-3:,1])
                        slope=(meanright-meanleft)/(datai[-2,0]-datai[1,0])
                        datai[:,1]=datai[:,1]-slope*(datai[:,0]-datai[1,0])-meanleft #subtracte the background
                        #datai[:,2]=np.sqrt(np.abs(datai[:,1]))   #need to recheck the error bar
                        if self.uipdburn.gidComboBox.currentText()=='Intensity':
                            if self.errorModel.budget:   # monitor term on the whole sum, u_M from the model
                                u=float(self.errorModel.monitor.relative(self.pilMonc[i]))
                                data.append([ctime*i,np.sum(datai[:,1])/self.pilMonc[i],np.sqrt((np.sum(datai[:,1])/self.pilMonc[i])**2*u**2+np.sum(datai[:,2]**2)/self.pilMonc[i]**2)])
                            else:
                                data.append([ctime*i,np.sum(datai[:,1])/self.pilMonc[i],np.sqrt(np.sum(datai[:,1])**2/self.pilMonc[i]**3+np.sum(datai[:,2]**2)/self.pilMonc[i]**2)])
                            self.uipdburn.plotWidget.canvas.ax.set_ylabel('Intensity')
                        elif self.uipdburn.gidComboBox.currentText()=='Location':
                            data.append([ctime*i,np.sum(datai[:,1]*datai[:,0])/np.sum(datai[:,1]),np.sqrt(np.sum(datai[:,0]**2*datai[:,2]**2)/np.sum(datai[:,1])**2+np.sum(datai[:,1]*datai[:,0])**2*np.sum(datai[:,2]**2)/np.sum(datai[:,1])**4)])
                        elif self.uipdburn.gidComboBox.currentText()=='Width':
                            location=np.sum(datai[:,1]*datai[:,0])/np.sum(datai[:,1])
                            datai[:,0]=(datai[:,0]-location)**2
                            data.append([ctime*i,np.sum(datai[:,1]*datai[:,0])/np.sum(datai[:,1]),np.sqrt(np.sum(datai[:,0]**2*datai[:,2]**2)/np.sum(datai[:,1])**2+np.sum(datai[:,1]*datai[:,0])**2*np.sum(datai[:,2]**2)/np.sum(datai[:,1])**4)])
                    data=np.array(data)
                    x=data[:,0]
                    y=data[:,1]
                    yerr=data[:,2]
                    if self.uipdburn.gidComboBox.currentText()=='Location':
                        self.uipdburn.plotWidget.canvas.ax.set_ylabel('Relative Location '+r'$[\AA^{-1}]$')
                        y=4.0*np.pi*np.sin((self.pilSelected_Dth[0]+(data[:,1]-cen)*self.pilatus.pix_size/self.pilSelected_PDist[0])/2.0)/self.pilSelected_Wavelength[0]
                        yerr=4.0*np.pi*np.cos((self.pilSelected_Dth[0]+(data[:,1]-cen)*self.pilatus.pix_size/self.pilSelected_PDist[0])/2.0)/self.pilSelected_Wavelength[0]*data[:,2]*self.pilatus.pix_size/2/self.pilSelected_PDist[0]
                        y=y-y[0]
                    if self.uipdburn.gidComboBox.currentText()=='Width':
                        self.uipdburn.plotWidget.canvas.ax.set_ylabel('FWHM '+r'$[\AA^{-1}]$')
                        y=np.sqrt(y)
                        yerr=0.5/y*yerr
                        y=4.0*np.pi*np.sin((y*self.pilatus.pix_size/self.pilSelected_PDist[0])/2.0)/self.pilSelected_Wavelength[0]
                        yerr=4.0*np.pi*np.cos((data[:,1]*self.pilatus.pix_size/self.pilSelected_PDist[0])/2.0)/self.pilSelected_Wavelength[0]*data[:,2]*self.pilatus.pix_size/2/self.pilSelected_PDist[0]
                    V.points(self.uipdburn.plotWidget.canvas.ax,x,y,yerr,joined=True)
                    if self.uipdburn.gidComboBox.currentText()=='Intensity':
                        self.uipdburn.plotWidget.canvas.ax.set_ylabel('Intensity')
                        pfit,pcov=curve_fit(self.expdecay,x,y,p0=[y[0],(x[-1]-x[0])/np.log(y[0]/y[-1])],sigma=yerr,maxfev=5000)
                        tauerr=int(pcov[1][1]**0.5)
                        tau=int(pfit[1])
                        V.fit_line(self.uipdburn.plotWidget.canvas.ax,x,self.expdecay(x,pfit[0],pfit[1]),colour_='r',ls='--',label=r'$\tau$'+' = '+str(format(tau,'.1e'))+' ('+str(format(tauerr,'.1e'))+') sec.')
                        V.legend(self.uipdburn.plotWidget.canvas.ax,loc=1)
                    self.uipdburn.plotWidget.canvas.ax.set_xlim(x[0],x[-1])
                    self.uipdburn.plotWidget.canvas.ax.set_title('File: '+self.specFileName+' S# '+listText(np.sort(self.selectedScanNums)))
                    self.uipdburn.plotWidget.canvas.draw()
                    self.command='GID Burn, scan='+str(self.selectedScanNums)+', Qz range=['+str(self.uipdburn.rangeLineEdit.text())+'], mode='+str(self.uipdburn.gidComboBox.currentText())
                except:
                    self.messageBox('Warning: It seems there is either not enough data points for burn test fitting (min: 3 points) or selected Qxy range is not correct!')
                    return
                 
