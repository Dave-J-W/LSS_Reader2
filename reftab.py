"""The Reflectivity tab in the main window: its Qz list and the close-up of a Qz's frames, Analyze and the data list,
Ref Patch (the joins of the scans, their checks and table, Known ratio, the bootstrap of the step errors), the merge
of identical scans, reference files, Qc and Qoff (proposed, typed, the subphase menu), the mask of dropped points,
the corrections and covariance, export and save, the workbook's entry and the line saying how a result was made (#525).

Moved out of mainwindow.py verbatim (#525, as burntabs.py moved the burn tabs): ``RefTab`` holds the methods, every
``MainWindow`` method named ``ref...``, ``pilRef...`` or with ``Ref`` in its name (``refreshCompare``, the Compare
tab's, and the MCA and GID ones excepted) and the ``REF_...`` constants, and ``MainWindow`` inherits them, so
``self.ref...`` calls, signal connections and the tests' spies are unchanged. The methods still work on the window's
state (``self.ui``, ``self.uirefpatch``, ``self.prefs``, ...); the numbers come from ``lss_core`` (``reflectivity``,
``stitching``, ``absorbers``, ``residuals``). tests/test_gui_ref_tab_fingerprint.py proves that the tab is built as
before.

What stays in mainwindow.py: the methods the tab uses that are not named so (``fresnel``, ``oneDjoin``,
``repeatsLegacy``, the Qc and Qoff buttons' set-up ``initFresnelButtons``, ``exportSample``), the Reduction options
and the window's settings as a whole.
"""
import os

import matplotlib as mpl
import numpy as np
from PyQt5 import uic
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtWidgets import QApplication, QDialog, QFileDialog, QProgressDialog, QPushButton

import statusprogress
from lss_core import absorbers, display, reflectivity, residuals, stitching
from lss_core import progress as progressmod
from lss_core import workbook as workbookmod
from lss_core.errors import script_kw
from lss_core.naming import listText
from lss_core.resources import resource
from mplwidget import index_labels
from TwoDDetector import TwoDDetector
from views import addendumtip
from views import plot as V
from views.listitems import QZ_ROLE, itemFrame, itemQz, itemScan


class RefTab:
    """The Reflectivity tab's methods of ``MainWindow`` (see the module's docstring)."""

    # #428 (owner, 2026-12-03): the Ref Patch window's share of the SpecPlot plot, at least its minimum (px)
    REF_PATCH_SHARE=(0.6,0.95)

    def refRoiShow(self,cen,sums=None,old=None):
        """The Reflectivity tab's close-up of the Qz selected: the frames at that Qz per Monc,
        absorber-corrected (their mean when several: sumFiles), as Analyze sums them; the boxes at ``cen``
        with ``sums`` (sumROI, netROI; made here before Analyze); ``old``: the centre before the peak
        search, its boxes dashed."""
        panel=getattr(self,'refRoi',None)
        if panel is None:
            return
        det=self.pilatus
        analysed=sums is not None
        try:
            boxes=display.roi_boxes(self.slit,cen,self.bg,self.dir)
            oldboxes=display.roi_boxes(self.slit,old,self.bg,self.dir) if old is not None else None
            if sums is None:
                d=self._roiDetector
                d.imageData,d.errorData,d.errors,d.monitorTerms=det.imageData,det.errorData,det.errors,det.monitorTerms
                vals=d.sumROI(slit=list(self.slit),cen=list(cen),dir=self.dir,bg=self.bg)
                net,neterr=d.netROI()
                sums=tuple(vals)+(net,neterr)
            sums=tuple(float(x) for x in sums)
        except (ValueError,IndexError,TypeError) as e:
            panel.clear('No ROI: %s' % e)
            return
        image,error=det.imageData,det.errorData
        region=display.roi_region(boxes+(oldboxes or []),image.shape,self.dir)
        if region is None:
            panel.clear('No ROI: the boxes are off the frame')
            return
        frames=list(self.selFrameNums)
        kind=self.pilFrameKind(frames[0])
        soft=hard=None
        for i in frames:
            s,h,_=display.saturation(self.pilData[i],self.pilSeconds(i),header=self.pilHeader(i))
            if s is not None:
                soft,hard=(s,h) if soft is None else (soft|s,hard|h)
        try:
            j=list(self.selectedPilFramesNums).index(frames[0])
            beam=display.direct_beam_pixel(float(self.xcenter[j]),float(self.ycenter[j]),float(self.alpha[j]),
                                           float(self.truealpha[j]),float(self.dth[j]),
                                           float(self._pilDistance0[j]))
        except (AttributeError,IndexError,TypeError,ValueError):
            beam=None
        cues=display.roi_cues(image,error,boxes,sums,self.dir,beam,None if soft is None else (soft,hard),kind)
        name=str(self.ui.pilCMapComboBox.currentText())
        try:
            cm=mpl.colormaps[name]
        except KeyError:
            cm=mpl.colormaps[display.DEFAULT_CMAP]
        sb=dict(boxes)['signal']
        what=('after Analyze: the boxes at the peak found (peakFind)%s; the numbers are R, R_Err and %%R_Err'
              % (', those before the search dashed' if old is not None else ', where the search started')
              if analysed else
              'before Analyze: the boxes at the starting centre (the SPEC beam position, or the typed Cen)')
        tip=('The frame%s at this Qz per Monc, absorber-corrected (sumFiles), as Analyze sums it; %s. Centre column '
             '%d, row %d; slit typed %d,%d, summed %d × %d px (slit − 2, PHYSICS_ISSUES P12).'
             % ('s' if len(frames)>1 else '',what,cen[0],cen[1],self.slit[0],self.slit[1],sb[3]-sb[2],sb[1]-sb[0]))
        title='Qz %.4f · %s' % (float(self.refQzSelected),self.pilTitle(frames[0]) if len(frames)==1 else
                                 'mean of %d frames' % len(frames))
        try:            # #192: the raw counts per second of the frames at this Qz, pooled
            rates=display.roi_rates([self.pilData[i] for i in frames],[self.pilErrorData[i] for i in frames],
                                    [self.pilSeconds(i) for i in frames],boxes)
        except (IndexError,TypeError,ValueError):
            rates=None
        panel.show({'image':image,'error':error,'region':region,'boxes':boxes,'old':oldboxes,'direction':self.dir,
                    'sums':sums,'rates':rates,'cues':cues,'saturated':None if soft is None else (soft,hard),'beam':beam,
                    'kind':kind,'title':title,'units':'counts / Monc, absorber-corrected','tip':tip,
                    'cmap':cm.with_extremes(bad=cm(0.0))})

    def refPlotWin(self):
#        if self.ui.gixSumCheckBox.checkState()==0:
#            self.ui.gixSumCheckBox.setCheckState(2)
#            self.messageBox('Warning:: Multiple frames selected, summing over all the frames for Reflectivity!!')
        if self.det!='Pilatus' or len(getattr(self,'selectedPilFramesNums',[]))==0:
            self.messageBox('Please load a scan and select its images before opening the reflectivity analysis')
            return
        self.refQzPending=False         # #588: the list is made again below; no close-up of the old one first
        self.ui.PlotWidget.setCurrentWidget(self.ui.refTab)
        self.ui.refCenCheckBox.setCheckState(0)
        self.ui.refComLineEdit.clear()
        if self.refpatchindex==1:
            self.ui.refDataListWidget.clear()
            self.ui.refNormRefListWidget.clear()
            self.refData=[]
            self.refInfo=[]             # #724: the labels go with their points (else an earlier Add's labels stay)
        self.refpatchindex=0  #different index for pilatus patch model
        if self.det=='Pilatus':
            self.updateRefPilPlotData()
            
        
       
    def updateRefPilPlotData(self,select=0):
        """The Qz list from the selected frames (one row per frame, or per Qz with merge-same-Qz ticked), then its
        row ``select`` selected (None: none; #588's refFollowFrames keeps the user's own)."""
        self.refRoi.clear('Select a Qz')          # the close-up empty until a Qz is chosen (was: its figure cleared)
        # (#588: the distance and colour map read here were never used, and an empty distance field mid-selection
        # stopped the list being made)
        self.ui.refQzListWidget.itemSelectionChanged.disconnect(self.refQzListSelectionChanged)
        self.ui.refQzListWidget.clear()
        self.scanframe={}
        self.refSortedFrameNums={}
        if self.ui.pilMergeSameQzCheckBox.checkState()!=0:
            j=0
            for key in sorted(self.pilFrameNumsWithSameQz.keys()):
                self.scanframe[key]={}
                for item in self.pilFrameNumsWithSameQz[key]:
                    ekey=itemScan(self.ui.imageListWidget.item(item))
                    if ekey in self.scanframe[key]:
                        self.scanframe[key][ekey].append(itemFrame(self.ui.imageListWidget.item(item)))
                    else:
                        self.scanframe[key][ekey]=[itemFrame(self.ui.imageListWidget.item(item))]
                if all(x==self.pilFrameAbsWithSameQz[key][0] for x in self.pilFrameAbsWithSameQz[key]):                   
                    self.ui.refQzListWidget.addItem('Qz= '+str(key)+'\t {S:F}= '+str(self.scanframe[key])+'\t Abs= '+str([self.pilFrameAbsWithSameQz[key][0]]))
                    self.ui.refQzListWidget.item(self.ui.refQzListWidget.count()-1).setData(QZ_ROLE,float(key))
                    self.refSortedFrameNums[j]=self.pilFrameNumsWithSameQz[key]
                    j=j+1
                else:
                    for i in range(len(self.pilFrameNumsWithSameQz[key])):
                        it=self.ui.imageListWidget.item(self.pilFrameNumsWithSameQz[key][i])
                        self.ui.refQzListWidget.addItem('Qz= '+str(key)+'\t {S:F}= '+str({itemScan(it):[itemFrame(it)]})+'\t Abs= '+str([self.pilFrameAbsWithSameQz[key][i]]))
                        self.ui.refQzListWidget.item(self.ui.refQzListWidget.count()-1).setData(QZ_ROLE,float(key))
                        self.refSortedFrameNums[j]=[self.pilFrameNumsWithSameQz[key][i]]
                        j=j+1
        else:
            j=0
            for i in self.selectedPilFramesNums:
                it=self.ui.imageListWidget.item(i)
                self.ui.refQzListWidget.addItem('Qz= '+str(self.pilFileQzs[i])+'\t {S:F}= '+str({itemScan(it):[itemFrame(it)]})+'\t Abs='+str(self.pil_AbsNum[i]))
                self.ui.refQzListWidget.item(self.ui.refQzListWidget.count()-1).setData(QZ_ROLE,float(self.pilFileQzs[i]))
                self.refSortedFrameNums[j]=[i]
                j=j+1
        self.ui.refQzListWidget.itemSelectionChanged.connect(self.refQzListSelectionChanged)
        self.refFollowed=self.refFrameKey()
        self.refQzPending=False
        if select is not None and self.ui.refQzListWidget.count()>select:
            self.ui.refQzListWidget.item(select).setSelected(True)

    def refFrameKey(self):
        """What the Qz list is made of (#588): the SPEC file, merge-same-Qz, and the selected frames as (scan,
        frame); None when no Pilatus frame is selected."""
        rows=list(getattr(self,'selectedPilFramesNums',[])) if getattr(self,'det',None)=='Pilatus' else []
        items=[self.ui.imageListWidget.item(int(i)) for i in rows]
        if not items or any(it is None for it in items):
            return None
        data,errors=getattr(self,'pilData',None) or {},getattr(self,'pilErrorData',None) or {}
        if any(i not in data or i not in errors for i in rows):     # #588 review: a read stopped by Cancel
            return None
        return (getattr(self,'specFileName',None),self.ui.pilMergeSameQzCheckBox.checkState()!=0,
                tuple((itemScan(it),itemFrame(it)) for it in items))

    def refFollowFrames(self,none=False):
        """#588 (owner, 2026-12-11: the frame list "auto-populates when you have any frames selected. No button
        press required"): after a settled frame selection the Qz list is the selected frames', without a change of
        tab. Frames unchanged: nothing is done, so the Qz chosen and the data list stay. Frames changed: the list is
        made again and the Qz row chosen before is chosen again if it is still there; otherwise none is, so that
        no close-up is computed on a tab not on show. No frames (or another detector): the list is emptied. The
        data list, Ref Patch's result and the comment are never touched here (the Reflectivity button still
        starts a new list). ``none``: no Pilatus frames are selected (no scan, or an MCA scan's)."""
        key=None if none else self.refFrameKey()
        if key is None:
            if self.ui.refQzListWidget.count() or getattr(self,'refFollowed',None) is not None:
                self.ui.refQzListWidget.clear()
                self.refSortedFrameNums={}
                self.refRoi.clear('Select frames on the Pilatus tab')
            self.refFollowed=None
            self.refQzPending=False
            return
        if key==getattr(self,'refFollowed',None) and self.ui.refQzListWidget.count():
            return
        picked=[it.text() for it in self.ui.refQzListWidget.selectedItems()]
        self.updateRefPilPlotData(select=None)
        lst=self.ui.refQzListWidget
        again=[k for k in range(lst.count()) if lst.item(k).text() in picked]
        if again:
            if self.ui.PlotWidget.currentWidget() is self.ui.refTab:
                lst.item(again[0]).setSelected(True)        # its close-up drawn at once (refQzListSelectionChanged)
            else:                                           # #588 review: chosen quietly; its close-up (and any
                lst.blockSignals(True)                      # message it gives) when the tab is shown (refTabShown)
                lst.item(again[0]).setSelected(True)
                lst.blockSignals(False)
                self.refQzPending=True

    def refTabShown(self,_index=None):
        """#588: a Qz chosen again quietly while the Reflectivity tab was not on show gets its close-up now."""
        if not getattr(self,'refQzPending',False) or self.ui.PlotWidget.currentWidget() is not self.ui.refTab:
            return
        self.refQzPending=False
        if self.ui.refQzListWidget.selectedItems():
            self.refQzListSelectionChanged()
        
    def refFramesGone(self,rows=None):
        """True (with one message) when frames behind the Qz list are no longer loaded.

        The list is built when Ref is pressed; changing the image selection afterwards
        leaves it pointing at frames that are not in memory (sweep walk, 2026-11-22:
        KeyError in refQzListSelectionChanged). ``rows``: list rows to check, the
        selected ones by default.
        """
        if getattr(self,'det',None)!='Pilatus':
            return False
        if rows is None:
            rows=[self.ui.refQzListWidget.row(it) for it in self.ui.refQzListWidget.selectedItems()]
        data=getattr(self,'pilData',None) or {}
        errors=getattr(self,'pilErrorData',None) or {}
        frames=getattr(self,'refSortedFrameNums',{})
        if all(i in data and i in errors for r in rows for i in frames.get(r,[])):
            return False
        self.messageBox('The Qz list is out of date: its frames are no longer selected. Select them and press Ref again.')
        return True

    def refQzListSelectionChanged(self):
        if len(self.ui.refQzListWidget.selectedItems())==0:
            return   #nothing selected in the Qz list, nothing to redraw
        if self.refFramesGone():
            return False
        self.refQzSelectedItems=self.ui.refQzListWidget.selectedItems()
        self.refQzSelected=itemQz(self.refQzSelectedItems[0])
        self.absfac=self.absorberModel()       
        self.dir=str(self.ui.refBGDirComboBox.currentText())
        if self.det=='Pilatus': 
            slitx=int(self.ui.refSlitLineEdit.text().split(',')[0])
            slity=int(self.ui.refSlitLineEdit.text().split(',')[1])
            self.slit=[slitx,slity]
            self.bg=float(self.ui.refBGOffLineEdit.text())           
            self.selFrameNums=self.refSortedFrameNums[self.ui.refQzListWidget.row(self.refQzSelectedItems[0])]
            cenx=self.pilatus.NCOLS-self.pilX[self.selFrameNums[0]]-1 #image was flipped left to right
            ceny=self.pilY[self.selFrameNums[0]]
            spot=self.refSpotStart(self.selFrameNums[0],[slitx,slity],self.bg,self.dir)
            if spot is not None:        # #347: a 1M frame, as Ref Patch finds and sums it
                (cenx,ceny),self.slit,self.dir=spot
                slitx,slity=self.slit
            self.mon=[self.pilMonc[i] for i in self.selFrameNums]
            self.absnum=[self.pil_AbsNum[i] for i in self.selFrameNums]
            self.noteMixedAbsorbers(self.absnum,'The frames at this Qz')
            try:            # the 2-D display's limits: an emptied Min or Max raised here (the sweep's walk, 2026-12-18)
                self.vmax=float(self.ui.pilMaxLineEdit.text())
                self.vmin=float(self.ui.pilMinLineEdit.text())
            except ValueError:
                self.vmax=self.vmin=None        # vmax is set again below, from the close-up; vmin is not read
            self.cen=[cenx,ceny]
            if self.ui.refCenCheckBox.checkState()==0:
                self.ui.refCenLineEdit.setText(str(self.cen[0])+','+str(self.cen[1]))
            else:
                self.cen=[int(self.ui.refCenLineEdit.text().split(',')[0]),int(self.ui.refCenLineEdit.text().split(',')[1])]  
            self.selData={}
            self.selErrorData={}
            if self.dir=='H':
                self.bg=self.bg*self.pil_Dist[self.selFrameNums[0]]*np.pi/180/self.pilatus.pix_size/slitx
            else:
                self.bg=self.bg*self.pil_Dist[self.selFrameNums[0]]*np.pi/180/self.pilatus.pix_size/slity         
            for i in self.selFrameNums:
                self.selData[i]=self.pilData[i]
                self.selErrorData[i]=self.pilErrorData[i]
            self.pilatus.setROI(self.selData,self.selErrorData,absfac=self.absfac,absnum=self.absnum,slit=self.slit,cen=self.cen,bg=self.bg,dir=self.dir,mon=self.mon,gain=self.pilGains([self.pilScanNum[i] for i in self.selFrameNums]))
            slit=[self.slit[1], self.slit[0]]
            cen=[self.cen[1], self.cen[0]]
            # the region of the strip drawn here until 2026-11-24 (setROI's centres) and its top, kept as
            # they were (tests/test_walk_crashes.py); the close-up is now the ROI panel (F71, refRoiShow)
            if self.dir=='H':
                self.refextent=[max(0,self.pilatus.bglcen-slit[1]), self.pilatus.bgrcen+slit[1]+1, cen[0]-slit[0], cen[0]+slit[0]+1]
                self.vmax=np.max(self.pilatus.imageData[cen[0]-slit[0]:cen[0]+slit[0]+1, max(0,self.pilatus.bglcen-slit[1]):self.pilatus.bgrcen+slit[1]+1])
            else:
                self.refextent=[cen[1]+slit[1]+1, cen[1]-slit[1], max(0,self.pilatus.bgucen-slit[0]), self.pilatus.bgdcen+slit[0]+1]
                # the region shown: the vertical background's centres (bglcen/bgrcen are the horizontal
                # one's, set only for 'H': AttributeError or a stale region; 2026-11-23)
                self.vmax=np.max(self.pilatus.imageData[max(0,self.pilatus.bgucen-slit[0]):self.pilatus.bgdcen+slit[0]+1,cen[1]-slit[1]:cen[1]+slit[1]+1])
            self.refZdata=self.pilatus.imageData
            self.refRoiStart=list(self.cen)       # the boxes before Analyze's peak search (dashed after it)
            self.refRoiShow(self.cen)


    def refSpotStart(self,i,slit,bg_deg,direction):
        """On a Pilatus 1M frame (#347): ((col, row), slit, direction) where Ref Patch finds the spot of frame ``i``
        and how it sums it: the scan's SpotTrack brought up to the frame through the selection's frames before it
        (``pilSpotGeometry``), peakLocate from its seed, and the slit and background direction turned with the 1M's
        frame (``reflectivity.frame_row(axis='columns')``). None on the 100K (its spot at the beam pixel), or
        when the frame cannot be read. On a scratch detector: the window's own is not touched."""
        try:
            if (self.specPar.get(self.pilScanNum[i],{}) or {}).get('DetectorModel')!='Pilatus 1M':
                return None
            det=getattr(self,'_refSpotDetector',None)
            if det is None:
                det=self._refSpotDetector=TwoDDetector('Pilatus')
            det.errors=self.pilatus.errors
            geo=self.pilSpotGeometry(i,list(self.selectedPilFramesNums),det)
            if not geo:
                return None
            _,info=reflectivity.frame_row(det,self.pilData[i],self.pilErrorData[i],self.pilMonc[i],
                                          (self.pilX[i],self.pilY[i]),float(self.pilFileQzs[i]),list(slit),
                                          float(bg_deg),direction,self.pil_Dist[i],low_qz_slit=False,**geo)
        except (ValueError,IndexError,KeyError,TypeError,ZeroDivisionError,AttributeError):
            self.log.info('Analyze: the 1M spot was not found',exc_info=True)
            return None
        turned='V' if direction=='H' else 'H'
        return [int(info['centre'][0]),int(info['centre'][1])],[int(v) for v in info['slit']],turned

    def setupRefBadPixelBox(self):
        """The "on" box of the ROI's own bad-pixel pass (F95 B3; #395), just after its factor field: off by
        default, the field (prefilled 10) greyed out until it is ticked."""
        from PyQt5.QtWidgets import QCheckBox
        box=QCheckBox('on',self)
        box.setObjectName('refBPCCheckBox')
        box.setChecked(False)
        addendumtip.tip(box,'Switches the ROI\'s own bad-pixel pass on, at the factor beside it.','ref.bad-pixel-roi-on')
        field=self.ui.refBPCFacLineEdit
        parent=field.parentWidget()
        lay=parent.layout() if parent is not None else None

        def find(layout):
            for k in range(layout.count()):
                it=layout.itemAt(k)
                if it.widget() is field:
                    return layout,k
                if it.layout() is not None:
                    r=find(it.layout())
                    if r:
                        return r
            return None
        found=find(lay) if lay is not None else None
        if found:
            found[0].insertWidget(found[1]+1,box)
        field.setEnabled(False)
        box.toggled.connect(field.setEnabled)
        self.refBPCCheckBox=box

    def refRoiBadPixelFactor(self):
        """The factor of the ROI's own bad-pixel pass (F95 B3), or None: the
        "on" box unticked (the default, #395) or the field empty leaves the
        ROI as the frame's correction left it."""
        box=getattr(self,'refBPCCheckBox',None)
        if box is not None and not box.isChecked():
            return None
        t=str(self.ui.refBPCFacLineEdit.text()).strip()
        try:
            v=float(t) if t else None
        except ValueError:
            return None
        return v if v and v>0 else None

    def refAnalyzeFromField(self):
        #Enter pressed in a parameter field: silent when no Qz is selected
        if len(self.ui.refQzListWidget.selectedItems())==0:
            return
        self.refAnalyze()

    def refAnalyze(self):
        if len(self.ui.refQzListWidget.selectedItems())==0:
            self.messageBox('Please select a Qz in the list first')
            return
        if self.refQzListSelectionChanged() is False:
            return False   #the frames of the list are gone; refFramesGone said so
        if self.det=='Pilatus':
            self.ui.refBadPixListWidget.clear()
            fac=float(self.ui.refSeaWinLineEdit.text())
            self.cenfit=1
            #Peak searching is dummy it is not doing anything#
            if self.ui.refCenCheckBox.checkState()!=0:
                self.cen=[int(self.ui.refCenLineEdit.text().split(',')[0]),int(self.ui.refCenLineEdit.text().split(',')[1])]
            start=list(self.cen)
            self.par=self.pilatus.peakFind(self.selData,self.selErrorData,slit=self.slit,cen=self.cen,absfac=self.absfac,absnum=self.absnum,fac=fac,mon=self.mon,cenfit=self.cenfit,gain=self.pilGains([self.pilScanNum[i] for i in self.selFrameNums]))
            self.cen=[int(np.floor(self.par[1])), int(np.floor(self.par[3]))]
            bfac=self.refRoiBadPixelFactor()                  # F95 B3: the ROI's own bad-pixel pass, off unless set
            if bfac and len(self.selFrameNums)==1:            # on the frame's counts at the boxes found, then the search again
                k=self.selFrameNums[0]   # selData is keyed by frame number (#404: [0] raised KeyError, a list no .keys())
                counts,fixed=reflectivity.roi_bad_pixel_pass(self.selData[k],self.cen,self.slit,self.bg,self.dir,bfac)
                if fixed:
                    err=np.array(self.selErrorData[k],float,copy=True)
                    for c,r in fixed:
                        err[r,c]=np.sqrt(max(counts[r,c],0.0))
                        self.ui.refBadPixListWidget.addItem('ROI pass: x %d, y %d' % (c,r))
                    self.par=self.pilatus.peakFind({k:counts},{k:err},slit=self.slit,cen=start,absfac=self.absfac,absnum=self.absnum,
                                                   fac=fac,mon=self.mon,cenfit=self.cenfit,
                                                   gain=self.pilGains([self.pilScanNum[i] for i in self.selFrameNums]))
                    self.cen=[int(np.floor(self.par[1])), int(np.floor(self.par[3]))]
            elif bfac:
                self.notify('The ROI bad-pixel pass works on one frame at a time; %d are selected, none corrected.'
                            % len(self.selFrameNums),title='Reflectivity',level='info')
            sig,sigerr,lbg,lbgerr,rbg,rbgerr=self.pilatus.sumROI(slit=self.slit,cen=self.cen,dir=self.dir,bg=self.bg)
            net,neterr=self.pilatus.netROI()
            self.pilatus.setROI(self.pilatus.imageData,self.pilatus.errorData,slit=self.slit,cen=self.cen,absfac=self.absfac,absnum=self.absnum,bg=self.bg,dir=self.dir,mon=None)
            self.refZdata=self.pilatus.imageData
            # one panel: the boxes at the peak found, those before the search dashed (owner, Q-IMG-16; F71)
            self.refRoiShow(self.cen,sums=(sig,sigerr,lbg,lbgerr,rbg,rbgerr,net,neterr),
                            old=start if list(start)!=list(self.cen) else None)
        self.fsig=net
        self.fsigerr=neterr
        self.fsigerrper=self.fsigerr/self.fsig*100.0
        self.ui.refQLineEdit.setText('%.4f'%float(str(self.refQzSelectedItems[0].text()).split()[1]))
        self.ui.refRLineEdit.setText('%.4e'%self.fsig)
        self.ui.refRErrLineEdit.setText('%.4e'%self.fsigerr)
        self.ui.refPerRErrLineEdit.setText('%.4f'%self.fsigerrper)
    
    def updateRefDataList(self):
        if self.refpatchindex==0 and (len(self.ui.refQzListWidget.selectedItems())==0 or getattr(self,'fsig',None) is None): #regular ref
            self.messageBox('Please select a Qz and analyze it first')
            return
        if self.refpatchindex==0: #regular ref
            self.promoteRefFlags()          # F95: no checks for Analyze; clears those of an earlier patch
            comments=str(self.refQzSelectedItems[0].text()).split('\t')[1:]
            self.refData.append([itemQz(self.refQzSelectedItems[0]),self.fsig,self.fsigerr])
            self.refShowSigmaQ(None)      # #864: an Analyze curve's σ_Q is fitted when a way is picked beside Qoff
            self.refInfo.append('#'+comments[0]+'\t'+comments[1]+'\t#Comments:'+str(self.ui.refComLineEdit.text()))
            self.ui.refDataListWidget.addItem('%.4f'%itemQz(self.refQzSelectedItems[0])+'\t'+'%.4e'%self.fsig+'\t'+'%.4e'%self.fsigerr+'\t'+self.refInfo[-1])
        else:  #pilatus patch ref
            self.promoteRefFlags()          # F95: the checks of this patch, now on show
            self.ui.refNormRefListWidget.clear()
            self.refFillDataList()
            self.refAutoProposeQoff()           # #429: a new Ref Patch result, its Qoff proposed before the first draw
        self.updateRefPlotData()
        
    def refAnalyzeAll(self):
        """Analyze and Accept every Qz of the list once, in the list's order, from its first row (#839, main man
        2026-12-23). It analysed the selected Qz, then the list from its second row on: with any Qz but the first
        selected, the first was never analysed and the selected one was accepted twice."""
        if len(self.ui.refQzListWidget.selectedItems())==0:
            self.messageBox('Please select a Qz in the list first')
            return
        if self.refFramesGone(range(self.ui.refQzListWidget.count())):
            return
        lst=self.ui.refQzListWidget
        lst.itemSelectionChanged.disconnect(self.refQzListSelectionChanged)
        lst.clearSelection()                    # the first row selected: refAnalyze reads the selection
        lst.itemSelectionChanged.connect(self.refQzListSelectionChanged)
        lst.item(0).setSelected(True)
        self.refAnalyze()
        self.updateRefDataList()
        self.progressDialog=QProgressDialog('Analyzing Images for reflectivity calculations','Abort',1,self.ui.refQzListWidget.count())
        self.progressDialog.setWindowModality(Qt.WindowModal)
        self.progressDialog.setWindowTitle('Wait')
        self.progressDialog.setAutoClose(True)
        self.progressDialog.setAutoReset(True)
        self.progressDialog.setMinimum(1)
        self.progressDialog.setMaximum(self.ui.refQzListWidget.count())
        self.progressDialog.show()
        allProg=self.startProgress('Analyzing images',max(self.ui.refQzListWidget.count()-1,1))
        for i in range(1,self.ui.refQzListWidget.count()):
            # self.disconnect(self.ui.refQzListWidget, SIGNAL('itemSelectionChanged()'),self.refQzListSelectionChanged)
            self.ui.refQzListWidget.itemSelectionChanged.disconnect(self.refQzListSelectionChanged)
            self.ui.refQzListWidget.item(i-1).setSelected(False)
            self.ui.refQzListWidget.itemSelectionChanged.connect(self.refQzListSelectionChanged)
            self.ui.refQzListWidget.item(i).setSelected(True)
            self.refAnalyze()
            self.updateRefDataList()
            self.progressDialog.setLabelText('Reading Frames for Qz= '+str(self.refQzSelected))     
            self.updateProgress()
            if self.stepProgress(allProg,text='Qz '+str(self.refQzSelected)) or self.progressDialog.wasCanceled()==True:
                break
        self.progressDialog.hide()
        self.finishProgress(allProg)
            
            
        
    def refShowPatched(self,rows):
        """The Reflectivity tab shows a patch's result ``rows`` (#724): the patch mode (refpatchindex 1), whose points
        have no labels, whatever mode the tab was put in while the patch window was open (the plain reflectivity
        button meanwhile switched it to the point mode and cleared its points; a patch finished after that wrote its
        output there with no labels, and the next redraw raised IndexError)."""
        self.refpatchindex=1
        self.refData=rows

    def delRefDataList(self):
        items=self.ui.refDataListWidget.selectedItems()
        for item in items:
            self.refData.pop(self.ui.refDataListWidget.row(item))
            if self.refpatchindex==0:
                self.refInfo.pop(self.ui.refDataListWidget.row(item))
            self.ui.refDataListWidget.takeItem(self.ui.refDataListWidget.row(item))
        self.updateRefPlotData()

    def pilRefPatchData(self):
        if self.det!='Pilatus' or len(getattr(self,'selectedPilFramesNums',[]))==0 or len(getattr(self,'selectedScanNums',[]))==0:
            self.messageBox('Please load a Pilatus scan and select its images before using Ref Patch')
            return
        self.refBootDiscard()     # #374: the bootstrap of the result on show is dropped, before this patch changes it
        old=getattr(self,'uirefpatch',None)
        if old is not None and old.isVisible() and not getattr(self,'refPatchEnded',True):
            self.refPatchEnded=True        # its Cancel message would describe the new patch
            old.close()
            self.refRestorePrevious()      # the result on show, before the unfinished patch began
            self.notify('The unfinished Ref Patch was abandoned for this new one.',title='Ref Patch',level='info')
        same=getattr(self,'uirefpatchsamescan',None)
        if same is not None and same.isVisible() and not getattr(self,'refSameEnded',True):
            self.refSameEnded=True
            same.close()
            self.refRestorePrevious()
            self.notify('The unfinished Ref Patch was abandoned for this new one.',title='Ref Patch',level='info')
        # what describes the result on show, put back if this patch is cancelled (F96)
        self.refPrevResult={a:getattr(self,a) for a in self.REF_RESULT_ATTRS if hasattr(self,a)}
        self.refpatchindex=1
        self.refJoins=[]
        self.refResultJoins=[]  # the join table of the result on show (F96)
        self.refAbsorberUsed=self.absorberModel()
        self.refDrops={}       # join number -> list of drop actions, for the script console
        self.refFactors={}     # join number -> (factor, error) used instead of the fitted one
        method=self.refPatchMethod()
        if self.ctrlClicked():    # F86: Ctrl+click runs the other path once
            method='legacy' if method=='joint' else 'joint'
            self.notify('Ctrl+click: this Ref Patch uses the %s fit (Reduction options: %s).' % (method,self.refPatchMethod()),
                        title='Ref Patch',level='info')
        self.refMethodUsed=method   # one method for the whole patch (the script line says it)
        self.refOutputUsed='averaged'   # the curve given, set when the patch finishes (#379, refOutputData)
        self.refOutputCD=None           # its CovData before normalisation (stitched or every point)
        self.refFoilPriorUsed=bool(self.prefs['patch_foil_prior']) and method!='legacy'   # #395, the whole patch
        self.refPriors={}      # join number -> (foil step, its error, Monc/Monp): the foil prior, for the covariance
        self.refBetweenScansUsed=bool(self.prefs['patch_between_scans']) and method!='legacy'   # #375, the whole patch
        self.refStepTerms={}   # join number -> the between-scan step error X added to its factor (#375)
        self.refKnownOverride={}   # join number -> the user's choice in the patch window
        self.refMerged=[]      # groups merged in the identical-scans dialog
        self.refRepeatsUsed='monitors'   # how they were merged (F81; 'mean' with the legacy preference)
        self.refDroppedScans=[]   # scans dropped in the identical-scans dialog
        self.refScanList=sorted(set(int(self.pilScanNum[i]) for i in self.selectedPilFramesNums))
        self.refPoints={}      # scans of which only some frames are selected
        for n in self.refScanList:
            chosen=[int(self.pilFrameNum[i]) for i in self.selectedPilFramesNums if self.pilScanNum[i]==n]
            listed=[int(self.pilFrameNum[i]) for i in range(len(self.pilScanNum)) if self.pilScanNum[i]==n]
            if chosen!=listed:
                self.refPoints[n]=chosen
        slitx=int(self.ui.refSlitLineEdit.text().split(',')[0]) #get the size of ROI
        slity=int(self.ui.refSlitLineEdit.text().split(',')[1])
        self.slit=[slitx,slity]        
        self.dir=str(self.ui.refBGDirComboBox.currentText()) #get the background offset direction
        bg=float(self.ui.refBGOffLineEdit.text())  #get the background offset
        self.command='Ref Patch, scans=['+listText(np.sort(self.selectedScanNums))+'], slits=['+listText(self.slit)+'], bg_angle='+str(bg)+', bg_direction='+str(self.dir)
        self.scanqzframe={}  #build a dictionary for all scans with their qz ranges and data for sorting the scans.
        self.scanqzmon={}    # the monitor of each of those points, for merging repeats (F81)
        self.pilRefPeakCen=[]
        self.pilBadPixInf = []  # build a list for the detailed info for corrected bad pix in RF signal ROI, which is shown for users
        self.refQzOf={}         # (scan, frame) -> the Qz of its point, for the marks (F95)
        self.refRowPoints={}    # scan -> the point (frame) number of each of its rows, for the mask (F92)
        self.refMaskUsed=[]     # (scan, point) left out by the mask (F92)
        self.refMaskedRows={}   # scan -> its rows left out by the mask, drawn apart (F92)
        self.refFlagsPending=[]
        self.refSaturated=[]    # (scan, point, n signal, n background): full counters in the boxes (#388)
        self.refChipBoundary=[] # (scan, point): signal box on a PILATUS3 chip boundary (#391)
        self.refMaskedBoxes=[]  # (scan, point, fraction): signal box largely in the 1M's gaps or bad pixels (#463)
        self.refRowBand=[]      # (scan, point, qz, share): a 1M box's share of a band along the row (#506, a flag)
        self.refRateRel={}      # (scan, point): the rate correction's relative error, the sidecar's term (#388)
        self.refErrorModel=self.errorModel   # recorded for the Script pane
        self.refRoiFactorUsed=self.refRoiBadPixelFactor()   # F95 B3, for the Script pane
        tracks={}               # scan -> the 1M's SpotTrack (#238), as Experiment.reflectivity keeps them
        for i in self.selectedPilFramesNums:
            # one point per frame: the same code a script uses (lss_core.reflectivity)
            qkey=self.pilScanNum[i]
            first=qkey not in self.scanqzframe
            geo={}
            if (self.specPar.get(qkey,{}) or {}).get('DetectorModel')=='Pilatus 1M':
                if qkey not in tracks:
                    tracks[qkey]=reflectivity.SpotTrack(self.pil_Wavelength[i],self.pil_Dist[i])
                geo=dict(axis='columns',track=tracks[qkey])
            row,info=reflectivity.frame_row(self.pilatus,self.pilData[i],self.pilErrorData[i],
                self.pilMonc[i],(self.pilX[i],self.pilY[i]),self.pilFileQzs[i],[slitx,slity],bg,
                self.dir,self.pil_Dist[i],
                low_qz_slit=first or self.ui.pilLowQzCorCheckBox.checkState()!=0,   # as coded: always on the first frame (PHYSICS_ISSUES P18)
                roi_bad_pixel_factor=self.refRoiBadPixelFactor(),                     # F95 B3: off unless set
                saturated=getattr(self,'pilSaturated',{}).get(i),tiers=getattr(self,'pilTiers',{}).get(i),
                sigma_rate=getattr(self,'pilSigmaRate',{}).get(i),**geo)
            if 'rate_rel' in info:
                self.refRateRel[(int(qkey),int(self.pilFrameNum[i]))]=info['rate_rel']
            nsat=info.get('saturated',(0,0,0))
            if any(nsat):
                self.refSaturated.append((int(qkey),int(self.pilFrameNum[i]),nsat[0],nsat[1]+nsat[2]))
            if info.get('chip_boundary'):
                self.refChipBoundary.append((int(qkey),int(self.pilFrameNum[i])))
            if info.get('masked',0.0)>=reflectivity.MASKED_WARN:
                self.refMaskedBoxes.append((int(qkey),int(self.pilFrameNum[i]),info['masked']))
            if 'row_band' in info:
                self.refRowBand.append((int(qkey),int(self.pilFrameNum[i]),float(self.pilFileQzs[i]),float(info['row_band'])))
            (cenx,ceny),(scenx,sceny)=info['centre'],info['expected']
            self.slit,self.bg=info['slit'],info['bg']
            if np.abs(cenx-scenx)>2:
                self.pilRefPeakCen.append([qkey,self.pilFrameNum[i],'x', np.abs(cenx-scenx)])
            if np.abs(ceny-sceny)>2:
                self.pilRefPeakCen.append([qkey,self.pilFrameNum[i],'y', np.abs(ceny-sceny)])
            pilbadpixloc=[list(p) for p in info.get('roi_corrected',[])]   # corrected inside the signal box, shown to the user (B3's pass first)
            badpix=self.pilbadpixLoc.get(i,[])   # not recorded when a background image is subtracted
            for j in range(len(badpix)):
                pilbadpixX=badpix[j][1]
                pilbadpixY=badpix[j][0]
                if cenx-(self.slit[0]+1)/2 < pilbadpixX < cenx+(self.slit[0]+1)/2 and ceny-(self.slit[1]+1)/2 < pilbadpixY < ceny+(self.slit[1]+1)/2:
                    pilbadpixloc.append([pilbadpixX, pilbadpixY])
            if len(pilbadpixloc)!=0:
                self.pilBadPixInf.append([qkey,self.pilFrameNum[i],pilbadpixloc])
            self.scanqzframe[qkey]=row if first else np.vstack((self.scanqzframe[qkey],row))
            self.scanqzmon.setdefault(qkey,[]).append(float(self.pilMonc[i]))
            self.refRowPoints.setdefault(qkey,[]).append(int(self.pilFrameNum[i]))
            self.refQzOf[(int(qkey),int(self.pilFrameNum[i]))]=float(np.atleast_1d(row)[0])
        self.refDoubtFor()          # #621: the monitor rule on the frames read, before repeats are merged
        try:
            self.pilrefsort=list(self.sortedScans(self.scanqzframe, mtype='qz'))
        except:
            return

        #print(self.scanqzframe)
        #print (self.pilrefsort)
        if self.refChipBoundary:
            self.notify('Ref Patch: the signal box touches a PILATUS3 chip boundary in %d point%s (%s): larger pixels '
                        'and charge sharing there; the points are kept.' % (len(self.refChipBoundary),
                        's' if len(self.refChipBoundary)!=1 else '',
                        ', '.join('S%d pt %d' % sp for sp in self.refChipBoundary[:8])
                        +(' ...' if len(self.refChipBoundary)>8 else '')),title='Ref Patch',level='info')
        if self.refMaskedBoxes:
            self.notify('Ref Patch: %d point%s had a quarter or more of the signal box in the detector\'s gaps or bad '
                        'pixels (%s): the rest of the box is summed and scaled up, as if as bright under them.'
                        % (len(self.refMaskedBoxes),'s' if len(self.refMaskedBoxes)!=1 else '',
                           ', '.join('S%d pt %d (%.0f %%)' % (s,p,100*f) for s,p,f in self.refMaskedBoxes[:8])
                           +(' ...' if len(self.refMaskedBoxes)>8 else '')),title='Ref Patch',level='warning')
        self.refPatchChecks()   # beam off centre, bad pixels in the ROI: a message and marks, no modal box (F95)
        if len(self.pilrefsort)==0:
            self.messageBox('Warning: no frame selected!!!')
        elif len(self.pilrefsort)==1:
            self.refApplyMask()
            self.refShowPatched(list(np.atleast_2d(self.scanqzframe[self.pilrefsort[0]])))   #a single frame is a 1-D row
           #print self.refData
            self.ui.PlotWidget.setCurrentWidget(self.ui.refTab)
            self.updateRefDataList()
        else:
            self.pilrefscanrag={}  #find the identical scans
            for key in self.scanqzframe:
                self.pilrefscanrag[key]=str(format(self.scanqzframe[key][0][0],'.3f'))+'_'+str(format(self.scanqzframe[key][-1][0],'.3f'))+'_'+str(len(self.scanqzframe[key]))
          #  print self.pilrefscanrag
            dd={}
            for key,value in self.pilrefscanrag.items():
                try:
                    dd[value].append(key)
                except:
                    dd[value]=[key]
          #  print dd
            self.pilrefsamescannum=[l for l in dd.values() if len(l)>1] #this is list with the identical scans numbers
          #  print self.pilrefsamescannum
            if len(self.pilrefsamescannum)!=0: #if identical scans found, give user choice to merge, patch, and drop scans. 
                self.messageBox('Identical scans were found! Please select your choices; regular patch is the default.')
                self.pilRefSameScan()
            else:
                self.pilRefPatch()
                
    def refPatchChecks(self):
        """F95 (owner, 2026-11-23, Q-UI-B6 and B3): frames whose beam centre
        is more than 2 px from the expected one, and frames with corrected
        bad pixels inside the signal box. One message (the details in the
        log) instead of two modal boxes; the points are marked on the
        Reflectivity plot and the bad pixels listed per Qz once the patch is
        on show (updateRefDataList promotes these flags)."""
        qz=getattr(self,'refQzOf',{})
        flags=[]
        for scan,frame,axis,off in self.pilRefPeakCen:
            flags.append(dict(kind='centre',scan=int(scan),frame=int(frame),qz=qz.get((int(scan),int(frame))),
                              axis=str(axis),pixels=float(off)))
        for scan,frame,pix in self.pilBadPixInf:
            flags.append(dict(kind='badpix',scan=int(scan),frame=int(frame),qz=qz.get((int(scan),int(frame))),
                              pixels=[[int(x),int(y)] for x,y in pix]))
        for scan,frame,_,share in getattr(self,'refRowBand',[]):   # #506: a flag only, the net is as measured
            if share>=reflectivity.ROW_BAND_WARN:
                flags.append(dict(kind='band',scan=int(scan),frame=int(frame),qz=qz.get((int(scan),int(frame))),
                                  share=float(share)))
        self.refFlagsPending=flags
        if not flags:
            return
        parts=[]
        for kind,what in (('centre','the beam centre is more than 2 px from the expected one'),
                          ('badpix','corrected bad pixels lie inside the signal box'),
                          ('band',"half or more of the signal box's net is a band along the beam's row, which the "
                                  'background boxes across the row leave in')):
            fr=sorted({(f['scan'],f['frame']) for f in flags if f['kind']==kind})
            if fr:
                parts.append('%s in %d frame%s (%s)' % (what,len(fr),'s' if len(fr)!=1 else '',self.refFramesText(fr)))
        self.notify('Ref Patch: '+'; '.join(parts)+'. These points are marked on the Reflectivity plot (open square: '
                    'beam off centre; cross: bad pixels; open circle: band along the row), the bad pixels are listed '
                    'per Qz under Bad Pixels, and the details are in the log.',title='Ref Patch',level='warning')
        for f in flags:
            self.log.info('Ref Patch check: scan %d frame %d (Qz %s): %s',f['scan'],f['frame'],f['qz'],
                          'beam centre %.1f px off in %s' % (f['pixels'],f['axis']) if f['kind']=='centre'
                          else "a band along the row is %.0f %% of the box's net (#506; kept as measured)" % (100*f['share'])
                          if f['kind']=='band'
                          else 'corrected bad pixels in the signal box at (x, y) %s' % f['pixels'])

    @staticmethod
    def refFramesText(frames,most=8):
        """'scan 7: frames 3, 4; scan 8: frame 0' for (scan, frame) pairs, cut after ``most`` frames."""
        out,shown=[],0
        for scan in sorted({s for s,_ in frames}):
            fs=[f for s,f in frames if s==scan]
            take=fs[:max(most-shown,0)]
            if not take:
                break
            shown+=len(take)
            out.append('scan %d: frame%s %s%s' % (scan,'s' if len(take)>1 else '',listText(take),', ...' if len(take)<len(fs) else ''))
        text='; '.join(out)
        return text+('; ...' if shown<len(frames) and not text.endswith('...') else '')

    def promoteRefFlags(self):
        """The checks of the patch now on show become the result's (F95)."""
        self.refFlags=list(getattr(self,'refFlagsPending',[])) if getattr(self,'refpatchindex',0)==1 else []
        w=self.ui.refBadPixListWidget
        w.clear()
        bad=sorted((f for f in self.refFlags if f['kind']=='badpix'),
                   key=lambda f:(f['qz'] if f['qz'] is not None else np.inf,f['scan'],f['frame']))
        for f in bad:
            w.addItem('Qz %s  S# %d F# %d: %s' % ('%.4f' % f['qz'] if f['qz'] is not None else '?',f['scan'],f['frame'],
                                                 ', '.join('(%d, %d)' % tuple(p) for p in f['pixels'])))

    def refScanOrder(self):
        """The scans of a Pilatus patch result in the patch's order (the colours of the Ref Patch window: a scan's
        position in pilrefsort; scans dropped in the identical-scans window are out of both); [] otherwise."""
        if getattr(self,'refpatchindex',0)!=1 or not getattr(self,'pilrefsort',None):
            return []
        return [s for s in self.pilrefsort if s in getattr(self,'scanqzframe',{})]

    def refPointScans(self,qz0):
        """For each point of the result (its Qz before Qoff and Qz^2, as drawRefFlags matches), the scans that have a
        point at that Qz: () when none is known (no Pilatus patch, a result from a workbook, a point no scan has)."""
        order=self.refScanOrder()
        if not order:
            return [()]*len(qz0)
        return V.scans_of(qz0,{s:np.asarray(self.scanqzframe[s],float).reshape(-1,np.atleast_2d(self.scanqzframe[s]).shape[-1])[:,0] for s in order})

    def drawRefFlags(self,ax,qz0,x,y):
        """Mark the points of the frames the Ref Patch checks flagged (F95):
        matched to the curve by their Qz; a point dropped from the curve has
        no mark."""
        self.refFlagMarks={}         # check -> the marked rows of the curve
        flags=getattr(self,'refFlags',[]) if getattr(self,'refpatchindex',0)==1 else []
        joins=getattr(self,'refResultJoins',[]) if getattr(self,'refpatchindex',0)==1 else []
        if len(qz0) and any((r.get('checks') or {}).get('slope_flagged') for r in joins):
            q=np.asarray(qz0,dtype=float)
            idx=sorted({int(k) for r in joins if (r.get('checks') or {}).get('slope_flagged') and r['checks'].get('q')
                        for k in np.nonzero((q>=r['checks']['q'][0]-1e-9)&(q<=r['checks']['q'][1]+1e-9))[0]})
            if idx:       # #231: the overlap of a join whose slope changes
                ax.plot(np.asarray(x)[idx],np.asarray(y)[idx],marker='D',ms=10,mfc='none',mec='tab:purple',mew=1.3,
                        ls='none',label='slope changes across the join')
                self.refFlagMarks['slope']=idx
        if not flags or len(qz0)==0:
            return
        qz0=np.asarray(qz0,dtype=float)
        styles=(('centre',dict(marker='s',ms=11,mfc='none',mec='tab:orange',mew=1.5,ls='none',
                               label='beam off centre (> 2 px)')),
                ('badpix',dict(marker='x',ms=10,color='tab:red',mew=1.5,ls='none',label='bad pixels in the ROI')),
                ('band',dict(marker='o',ms=12,mfc='none',mec='tab:green',mew=1.3,ls='none',
                             label='band along the row: half the box or more')))
        for kind,style in styles:
            idx=set()
            for f in flags:
                if f['kind']==kind and f['qz'] is not None:
                    k=int(np.argmin(np.abs(qz0-f['qz'])))
                    if abs(qz0[k]-f['qz'])<5e-5:
                        idx.add(k)
            if idx:
                idx=sorted(idx)
                ax.plot(np.asarray(x)[idx],np.asarray(y)[idx],**style)
                self.refFlagMarks[kind]=idx

    def pilRefPatch(self):            
        Dialog=QDialog(self)                
        self.uirefpatch=uic.loadUi(resource('refpatch.ui'), Dialog)
        self.uirefpatch.show()
        self.pilreforder=0
        self.refApplyMask()                  # F92: masked points left out from the start, after repeats are merged
        self.uirefpatch.dropPushButton.clicked.connect(self.pilRefPatchDrop)
        self.uirefpatch.nextPushButton.clicked.connect(self.pilRefPatchNext)
        from PyQt5.QtWidgets import QCheckBox, QLabel
        box=QCheckBox('Known ratio',Dialog)
        box.setObjectName('knownRatioCheckBox')
        lab=QLabel('',Dialog)
        lab.setObjectName('knownRatioLabel')
        lay=self.uirefpatch.horizontalLayout
        lay.insertWidget(lay.indexOf(self.uirefpatch.nextPushButton),lab)
        lay.insertWidget(lay.indexOf(self.uirefpatch.nextPushButton),box)
        self.uirefpatch.knownRatioCheckBox,self.uirefpatch.knownRatioLabel=box,lab
        box.toggled.connect(self.pilRefPatchKnownToggled)
        self.initRefPatchSteps(Dialog)   # F96: Back, Cancel, the join table
        restore=QPushButton('Restore all',Dialog)
        restore.setObjectName('restoreAllPushButton')
        restore.setToolTip('Bring back every masked point of these scans (the drops of earlier patches, kept in the '
                           'workbook as the mask) and the drops of this patch: the patch starts again from the first '
                           'join with all the selected frames (owner, F92). Undo of single drops is Back')
        lay=self.uirefpatch.horizontalLayout
        lay.insertWidget(lay.indexOf(self.uirefpatch.dropLineEdit)+1,restore)
        self.uirefpatch.restoreAllPushButton=restore
        restore.clicked.connect(self.refRestoreAll)
        self.refScale={self.pilrefsort[0]:1.0}   # scale already applied to each scan's data
        # unscaled copies of the scans as the joins start (the joins scale them in place, trap T3):
        # the covariance export replays the patch from these
        self.refPatchInput={k:np.array(v,dtype=float) for k,v in self.scanqzframe.items()}
        self.refPatchOrder=list(self.pilrefsort)
        self.refPatchPoints={k:list(self.refRowPoints.get(k,[])) for k in self.scanqzframe}   # each row's point (F92)
        self.refInfoShown=None
        self.pilRefPatchPlot()

    # ---- F96 (owner, 2026-11-23, Q-UI-B7): Back, a Cancel that says so, the join table ----

    REF_JOIN_COLUMNS=('Join','Scans','Factor','± %','From','Dropped','Note')
    # what describes the reflectivity on show (Script pane, recipe, provenance line); a cancelled patch puts them back
    REF_RESULT_ATTRS=('refpatchindex','refDrops','refFactors','refMethodUsed','refKnownOverride','refMerged',
                      'refFoilPriorUsed','refPriors','refBetweenScansUsed','refStepTerms',
                      'refMaskUsed','refMaskedRows',
                      'refRepeatsUsed','refDroppedScans','refScanList','refPoints','slit','dir','command',
                      'refErrorModel','refPatchInput','refPatchOrder','refScale','refResultJoins','refAbsorberUsed',
                      'refRoiFactorUsed','refOutputUsed','refOutputCD','refDoubtUsed','refDoubtLeftOut','refDoubtGone',
                      'refDoubtInput','refDoubtJudged','refDoubtStale')

    def initRefPatchSteps(self,Dialog):
        """Back, Cancel and the join table of the patch window. Every Drop
        and every Next is a step that Back undoes; Cancel, Esc or closing the
        window stops the patch and says so (never silently)."""
        from PyQt5.QtWidgets import QPushButton, QTableWidget, QHeaderView, QAbstractItemView
        ui=self.uirefpatch
        lay=ui.horizontalLayout
        back=QPushButton('<< Back',Dialog)
        back.setObjectName('backPushButton')
        back.setToolTip('Undo the last step: the last Drop, or the last join accepted with Next (that join comes '
                        'back as you left it, its drops kept, so that you can drop more or change the known ratio). '
                        'Press again to go further back, down to the first join as it opened.')
        lay.insertWidget(lay.indexOf(ui.nextPushButton),back)
        cancel=QPushButton('Cancel',Dialog)
        cancel.setObjectName('cancelPushButton')
        cancel.setToolTip('Stop this Ref Patch. The Reflectivity tab keeps what it showed before. The Messages pane '
                          'says at which join the patch stopped, and the log lists the joins accepted so far. Esc '
                          'and closing the window do the same.')
        lay.addWidget(cancel)
        table=QTableWidget(0,len(self.REF_JOIN_COLUMNS),Dialog)
        table.setObjectName('joinTableWidget')
        table.setHorizontalHeaderLabels(list(self.REF_JOIN_COLUMNS))
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        rows3=table.horizontalHeader().sizeHint().height()+3*table.verticalHeader().defaultSectionSize()+6
        table.setMinimumHeight(rows3)      # three joins visible (NX 6-9 has three), then it scrolls
        table.setMaximumHeight(rows3+table.verticalHeader().defaultSectionSize())
        table.setToolTip('The joins of this patch: those accepted with Next, then the one on show (in italics). '
                         'Factor: what scales the new scan (± its error in per cent); From: joint (the joint fit), '
                         'legacy (the legacy fit) or known ratio (the calibrated foils); Dropped: the point numbers typed for Drop. The table is '
                         'kept with the result: in the tooltip of the line under the Reflectivity plot, and in the '
                         'workbook\'s Saved settings when the result is saved.')
        ui.gridLayout.addWidget(table,3,0)
        self.placeOverSpecPlot(Dialog,(960,760))   # #428: top right of the SpecPlot, room for the plot and the table
        ui.backPushButton,ui.cancelPushButton,ui.joinTableWidget=back,cancel,table
        back.clicked.connect(self.pilRefPatchBack)
        cancel.clicked.connect(Dialog.reject)
        Dialog.finished.connect(lambda result,d=Dialog: self.pilRefPatchFinished(d))
        self.refHistory=[]        # snapshots before each step, for Back
        self.refJoins=[]          # the accepted joins (refJoinRow)
        self.refPatchEnded=False  # set when the patch finishes or stops with a message of its own

    def refPatchEnd(self,finished=True):
        """Close the patch window without the Cancel message: the patch
        finished, or (``finished`` False) stopped with a message of its own,
        which leaves the result on show as it was."""
        self.refPatchEnded=True
        self.uirefpatch.close()
        if not finished:
            self.refRestorePrevious()

    def refRestorePrevious(self):
        """Put back what describes the reflectivity on show (Script pane,
        recipe, provenance line) after a patch that did not finish."""
        prev=getattr(self,'refPrevResult',None)
        if prev is None:
            return
        for a in self.REF_RESULT_ATTRS:
            if a in prev:
                setattr(self,a,prev[a])
            elif hasattr(self,a):
                delattr(self,a)
        self.refPrevResult=None

    def refSnapshot(self):
        """What a step can change: kept so that Back can restore it (the joins
        scale the scans in place, trap T3, so the arrays are copied)."""
        data=getattr(self,'pilrefdata',None)
        return dict(order=self.pilreforder,
                    frames={k:np.array(v,copy=True) for k,v in self.scanqzframe.items()},
                    data=None if data is None else np.array(data,copy=True),
                    scale=dict(self.refScale),factors=dict(self.refFactors),priors=dict(getattr(self,'refPriors',{})),
                    steps=dict(getattr(self,'refStepTerms',{})),
                    drops={k:[list(d) for d in v] for k,v in self.refDrops.items()},
                    known=dict(self.refKnownOverride),joins=[dict(r) for r in self.refJoins])

    def refPatchClosed(self):
        """True when no patch window is open: its step buttons then do
        nothing. A closed window's buttons cannot be pressed by a person, but
        the crash sweep presses hidden buttons, and after a cancel or a
        Restore all whose new patch did not open, what they act on is gone
        (found by the sweep, 2026-11-25)."""
        return getattr(self,'refPatchEnded',True)

    def pilRefPatchBack(self):
        if self.refPatchClosed():
            return
        if not getattr(self,'refHistory',None):
            self.notify('Nothing to go back to: this is the first join as it opened.',title='Ref Patch',level='info')
            return
        s=self.refHistory.pop()
        self.pilreforder=s['order']
        self.scanqzframe=s['frames']
        if s['data'] is not None:
            self.pilrefdata=s['data']
        self.refScale,self.refFactors,self.refDrops=s['scale'],s['factors'],s['drops']
        self.refPriors=s.get('priors',{})
        self.refStepTerms=s.get('steps',{})
        self.refKnownOverride,self.refJoins=s['known'],s['joins']
        self.refInfoShown=None
        self.uirefpatch.nextPushButton.setText('Next>>')
        self.pilRefPatchPlot()

    def pilRefPatchFinished(self,dialog):
        """The patch window closed: by the patch itself (finished, or stopped
        with its own message), or by Cancel, Esc or the window's close button,
        which must not abandon the patch silently (Q-UI-B7)."""
        if dialog is not getattr(self,'uirefpatch',None) or getattr(self,'refPatchEnded',True):
            return
        self.refPatchEnded=True
        self.refRestorePrevious()
        n=len(self.pilrefsort)-1
        j=min(self.pilreforder,n-1)
        done=len(self.refJoins)
        self.log.info('Ref Patch cancelled; joins accepted:\n%s',self.refJoinsText() or 'none')
        self.notify('Ref Patch cancelled at join %d of %d (scans %s and %s): the Reflectivity tab is unchanged. '
                    '%s Press Ref Patch to start again.'
                    % (j+1,n,self.pilrefsort[j],self.pilrefsort[j+1],
                       'The %d join%s accepted so far %s listed in the log.' % (done,'s' if done!=1 else '','are' if done!=1 else 'is')
                       if done else 'No join had been accepted.'),
                    title='Ref Patch',level='warning')

    def refJoinRow(self,info,factor):
        """One row of the join table for the join of ``info`` (refJoinInfo),
        accepted with ``factor`` ((value, error), or None: the fitted one)."""
        j=info['join']
        note=str(info.get('note','') or '')
        # the words of the script's method= and factors= (a live replay rebuilds the joins from them)
        if j in getattr(self,'refFactors',{}):
            source='known ratio'
        elif self.refActiveMethod()=='legacy' or 'legacy fit used' in note:
            source='legacy'        # the note says when the joint fit was impossible
        elif (info.get('prior') or {}).get('use'):
            source='joint + foils'
        else:
            source='joint'
        fe=factor if factor is not None else info.get('patch')
        f,e=(None,None) if fe is None else (float(fe[0]),float(fe[1]))
        return dict(join=j+1,scans=[int(info['a']),int(info['b'])],factor=f,error=e,source=source,
                    dropped=[int(d) for ds in self.refDrops.get(j,[]) for d in ds],note=note,
                    checks=dict(info.get('checks') or {}))

    def refJoinCells(self,r):
        rel='' if not r['factor'] or r['error'] is None else '%.2f' % (100*abs(r['error']/r['factor']))
        note='; '.join([r['note']]*bool(r['note'])+[t for t,_ in self.refCheckTags(r.get('checks'))])
        return [str(r['join']),'%d → %d' % tuple(r['scans']),'' if r['factor'] is None else '%.5g' % r['factor'],rel,
                r['source'],', '.join(str(d) for d in r['dropped']),note]

    def refJoinsText(self,joins=None):
        """The join table as text (log, tooltips)."""
        rows=self.refJoins if joins is None else joins
        lines=[]
        for r in rows:
            join,scans,f,rel,source,dropped,note=(c or '-' for c in self.refJoinCells(r))
            line='join %s, scans %s: factor %s ± %s %% (%s)' % (join,scans,f,rel,source)
            if r['dropped']:
                line+=', dropped %s' % dropped
            if note!='-':
                line+='; %s' % note
            lines.append(line)
        return '\n'.join(lines)

    def updateRefJoinTable(self):
        """The accepted joins, then the one on show (italic)."""
        from PyQt5.QtWidgets import QTableWidgetItem
        table=getattr(self.uirefpatch,'joinTableWidget',None)
        if table is None:
            return
        rows=[(r,False) for r in self.refJoins]
        info=self.refInfoShown
        if info is not None and info.get('join')==self.pilreforder and self.pilreforder<len(self.pilrefsort)-1:
            known=info['known'] is not None and self.uirefpatch.knownRatioCheckBox.isChecked()
            factor=(info['known'][0],info['known'][0]*info['known'][1]) if known else None
            r=self.refJoinRow(info,factor)
            if known:
                r['source']='known ratio'
            r['note']=('on show; '+r['note']) if r['note'] else 'on show'
            rows.append((r,True))
        table.setRowCount(len(rows))
        for i,(r,pending) in enumerate(rows):
            for k,text in enumerate(self.refJoinCells(r)):
                item=QTableWidgetItem(text)
                if k==len(self.REF_JOIN_COLUMNS)-1 and text:
                    why=[w for _,w in self.refCheckTags(r.get('checks'))]
                    item.setToolTip('\n\n'.join([text]+why))   # the note in full (the column elides it), the checks' why
                if pending:
                    f=item.font()
                    f.setItalic(True)
                    item.setFont(f)
                table.setItem(i,k,item)
        self.uirefpatch.backPushButton.setEnabled(bool(self.refHistory))

    def refJoinCheckReport(self):
        """One message for the finished patch's join checks (#231): the joins
        whose step is the monitor's (P29), whose step is far off the truth, or
        whose slope changes; and, once per SPEC file, the run's verdict when
        three or more slit-change joins with a known truth show P29
        (lss_core.joinchecks.p29_run). The why is in the join table's tooltips."""
        from lss_core import joinchecks as jc
        rows=getattr(self,'refResultJoins',[]) or []
        found=[]
        for r in rows:
            tags=[t for t,_ in self.refCheckTags(r.get('checks'))]
            if tags:
                found.append('join %d (%d→%d): %s' % (r['join'],r['scans'][0],r['scans'][1],', '.join(tags)))
        if found:
            only_p29=all('P29' in f and 'off the' not in f and 'slope' not in f for f in found)
            self.notify('Ref Patch checks: %s. The why is in the join table\'s tooltips; nothing was changed.'
                        % '; '.join(found),title='Ref Patch',level='info' if only_p29 else 'warning')
        judged=[jc.JoinCheck(r['join'],r['scans'][0],r['scans'][1],0.0,0.0,0.0,0.0,step=r['checks'].get('step'),
                             mon_ratio=r['checks'].get('monitor'),p29=r['checks'].get('p29'))
                for r in rows if (r.get('checks') or {}).get('p29') is not None]
        run=jc.p29_run(judged)
        told=getattr(self,'refP29Told',set())
        key=os.path.abspath(getattr(self,'specFileName','') or '')
        if run.affected_run and key not in told:
            told.add(key)
            self.refP29Told=told
            self.notify('Ref Patch: %s' % run.verdict,title='Ref Patch',level='warning')

    def refMonitorChange(self,a,b):
        """Monc/Monp of scan b over scan a at their overlap (P29), or None."""
        try:
            da,db=self.specData[a],self.specData[b]
            return reflectivity.monitor_change(da['L'],da['Monc'],da['Monp'],db['L'],db['Monc'],db['Monp'])
        except (KeyError,TypeError,IndexError):
            return None

    def refPatchMethod(self):
        """How Ref Patch fits the factor at a join: 'joint' or 'legacy' (preference)."""
        m=self.prefs.get('ref_patch_method',reflectivity.DEFAULT_PATCH_METHOD)
        return m if m in reflectivity.PATCH_METHODS else reflectivity.DEFAULT_PATCH_METHOD

    def refFoilSet(self):
        """(Foils, {scan: absorber setting}) of the patch's scans for the covariance of the foils (#373), or None
        (no calibrated foils at the energy, or the preference off), as refCovData takes them."""
        wl=self.specPar.get(self.refPatchOrder[0],{}).get('Wavelength')
        if not (self.prefs['calibrated_foils'] and isinstance(wl,(int,float)) and wl>0):
            return None
        foils=absorbers.calibrated(absorbers.energy_kev(wl))
        if foils is None:
            return None
        return foils,{k:self.specPar.get(k,{}).get('Absorber') for k in self.refPatchOrder}

    def refOutputData(self,chain):
        """#379, #341 (owner, 2026-12-02): the rows of the curve the finished Ref Patch gives, from the averaged
        ``chain`` it stepped through. The preference Reflectivity output: 'stitched' (default; every factor fitted,
        then the measured points merged where Qz coincide) or 'points' (every point kept), made by
        experiment.output_curve from the unscaled scans with the patch's drops, foil prior and step terms, as
        Experiment.reflectivity makes it; or 'averaged', the chain itself. The legacy fit and known ratios give
        the chain, and so does a patch the stitched fit refuses (drops of the merged curve): a message says why.
        Sets refOutputUsed and refOutputCD."""
        from lss_core import experiment as expmod
        self.refOutputCD=None
        self.refOutputUsed='averaged'
        want=self.refPatchOutput()
        method=getattr(self,'refMethodUsed',None) or reflectivity.DEFAULT_PATCH_METHOD
        from lss_core import patching as _patching
        used=expmod.output_used(want,method,getattr(self,'refFactors',None))
        why=None
        if used!='averaged':
            try:
                steps=dict(getattr(self,'refStepTerms',None) or {}) if getattr(self,'refBetweenScansUsed',False) else None
                priors=getattr(self,'refPriors',None) or None
                args=(self.refPatchInput,list(self.refPatchOrder),{k:[list(d) for d in v] for k,v in self.refDrops.items()},
                      used,steps,dict(priors) if priors else None,self.refFoilSet())
                boot=_patching.step_error_mode()=='bootstrap'
                cd=expmod.output_curve(*args,step_error='sandwich' if boot else None)   # #374: the first stage
            except Exception as e:
                why=str(e)
            else:
                self.refOutputUsed,self.refOutputCD=used,cd
                if boot:
                    self.refStartBootstrap(args,cd)
                return [list(r) for r in cd.array()]
        elif want!='averaged' and method!='legacy':
            why='known ratios are a legacy-patch option (the stitched patch takes the foils as a prior)'
        if why:
            self.notify('Ref Patch: the averaged chain is the output, not the %s one: %s.'
                        % ('every-point' if want=='points' else 'stitched',why),title='Ref Patch',level='info')
        return chain

    # #374 (owner, 2026-12-08: "Show the join from initial fits then keep chomping on it and update the error bar on
    # the plot later"): the stitched output is shown at once with the fits' own step errors (sandwich), and the
    # bootstrap of the whole guard (patching.bootstrap_joint_factor, 1-6 s) runs on a thread; its error bars replace
    # them when it is done. A new patch drops it; Export and Save wait for it; the automatic save waits for it too, so
    # that the workbook gets one version, the bootstrap's
    REF_BOOT_POLL_MS=100

    def refStartBootstrap(self,args,first):
        """Start the second stage of the stitched output ``first`` (#374): experiment.output_curve(*args,
        step_error='bootstrap') on a thread, polled by refBootPoll. Its status-bar line has a Cancel, which keeps the
        fits' own errors."""
        from lss_core import experiment as expmod
        self.refBootDiscard()
        task=progressmod.BackgroundTask(lambda progress:expmod.output_curve(*args,step_error='bootstrap'),
                                        label='Ref Patch: error bars',name='lss-ref-boot')
        self.refBoot=dict(task=task,first=first,save=False)
        timer=getattr(self,'refBootTimer',None)
        if timer is None:
            timer=self.refBootTimer=QTimer(self)
            timer.timeout.connect(self.refBootPoll)
        timer.start(self.REF_BOOT_POLL_MS)
        self.statusProgress.refresh()

    def refBootDiscard(self):
        """Drop the bootstrap under way (#374; a new patch starts): its thread ends by itself and its result is not
        used. The result on show keeps the fits' own errors, and its automatic save, if it waited, is made now,
        while the window still describes it."""
        b=getattr(self,'refBoot',None)
        if b is None:
            return
        self.refBoot=None
        self.refBootTimer.stop()
        b['task'].cancel()
        if b['save'] and getattr(self,'refOutputCD',None) is b['first']:     # not after a remake replaced it
            self.autoSave('ref')

    def refBootPoll(self,force=False):
        """The second stage's timer (#374): when the bootstrap is done, its curve replaces the first one if that is
        still on show; stopped (Cancel) or failed, the fits' own errors stay, with a message. Not while the window
        waits for other work (waitingForTask: the Qoff proposal of the same Finish!, a frame read), whose events
        would otherwise redraw the curve in the middle of it, unless ``force`` (refWaitForErrors)."""
        b=getattr(self,'refBoot',None)
        if b is None:
            if getattr(self,'refBootTimer',None) is not None:
                self.refBootTimer.stop()
            return
        if getattr(self,'waitingForTask',0) and not force:
            return
        task=b['task']
        self.statusProgress.refresh()
        stopped=task.progress.cancelled
        if not (task.done or stopped):
            return
        self.refBoot=None
        self.refBootTimer.stop()
        why=None
        applied=False
        if stopped:
            why='was stopped'
        elif task.error is not None:
            why='failed (%s)' % task.error
        elif self.refOutputShown() is b['first']:
            self.refBootApply(task.result,b['first'])
            applied=True
        if why:
            self.notify("Ref Patch: the bootstrap of the step errors %s; the error bars stay the fits' own." % why,
                        title='Ref Patch',level='info')
        if b['save'] and not applied and getattr(self,'refOutputCD',None) is b['first']:
            self.scheduleAutoSave('ref')
        self.statusProgress.refresh()

    def refBootApply(self,cd,first):
        """Show the bootstrap's stitched output ``cd`` in place of ``first`` (#374): its rows, its covariance and
        the plot; the automatic save follows (updateRefPlotData). The message says how much the error bars grew."""
        old=np.asarray(first.array(),float)
        self.refOutputCD=cd
        self.refShowPatched([list(r) for r in cd.array()])
        self.refFillDataList()
        self.updateRefPlotData()
        new=np.asarray(cd.array(),float)
        size=''
        if old.shape==new.shape:
            ok=old[:,2]>0
            if ok.any():
                k=new[ok,2]/old[ok,2]
                size=' (× %.2f to %.2f, median %.2f)' % (k.min(),k.max(),np.median(k))
        self.notify("Ref Patch: the error bars are now the bootstrap's%s; they were the fits' own." % size,
                    title='Ref Patch',level='info')

    def refWaitForErrors(self):
        """Export and Save wait for the bootstrap under way (#374), handling events (Cancel in the status bar
        keeps the fits' own errors)."""
        b=getattr(self,'refBoot',None)
        if b is None:
            return
        self.waitingForTask=getattr(self,'waitingForTask',0)+1
        try:
            while getattr(self,'refBoot',None) is b and not (b['task'].wait(0.02) or b['task'].progress.cancelled):
                self.statusProgress.refresh()
                QApplication.processEvents()
        finally:
            self.waitingForTask-=1
        if getattr(self,'refBoot',None) is b:
            self.refBootPoll(force=True)

    def refFillDataList(self):
        """The Ref Patch result's rows in the data list (Qz, R, dR)."""
        self.ui.refDataListWidget.clear()
        for r in self.refData:
            self.ui.refDataListWidget.addItem('%.4f'%r[0]+'\t'+'%.4e'%r[1]+'\t'+'%.4e'%r[2])

    def refOutputShown(self):
        """refOutputCD when the reflectivity on show is that output (its rows unchanged), else None."""
        cd=getattr(self,'refOutputCD',None)
        if cd is None or getattr(self,'refpatchindex',0)!=1 or len(self.refData)==0:
            return None
        shown=np.asarray(self.refData,dtype=float)
        if shown.ndim!=2 or shown.shape[1]<3 or not np.array_equal(shown[:,:3],cd.array()):
            return None
        return cd

    def refPatchOutput(self):
        """The curve Ref Patch gives (preference, #379): 'stitched', 'points' or 'averaged'."""
        from lss_core import experiment as expmod
        o=self.prefs.get('ref_patch_output',expmod.DEFAULT_REF_OUTPUT)
        return o if o in expmod.REF_OUTPUTS else expmod.DEFAULT_REF_OUTPUT

    def refActiveMethod(self):
        """The method of the patch in progress (set when it starts), else the preference."""
        return getattr(self,'refMethodUsed',None) or self.refPatchMethod()

    def refJoinInfo(self):
        """Fitted factor, known absorber ratio and the choice for the join on show."""
        j=self.pilreforder
        a,b=self.pilrefsort[j],self.pilrefsort[j+1]
        old=self.scanqzframe[a] if j==0 else self.pilrefdata
        note=''
        try:
            f,e,note=reflectivity.join_factor(old,self.scanqzframe[b],self.refActiveMethod())
            patch=(f,e)
        except Exception:
            patch=None
        known=None
        step=None
        pa,pb=self.specPar.get(a,{}),self.specPar.get(b,{})
        wl=pb.get('Wavelength')
        if (self.prefs['calibrated_foils'] and isinstance(wl,(int,float)) and wl>0 and pa.get('Wavelength')==wl
                and isinstance(pa.get('Absorber'),(int,float)) and isinstance(pb.get('Absorber'),(int,float))):
            foils=absorbers.calibrated(absorbers.energy_kev(wl))
            if foils is not None:
                try:
                    qz=float(np.atleast_2d(self.scanqzframe[b])[0][0])   # where the overlap starts
                    r,rel=foils.step(pa['Absorber'],pb['Absorber'],qz=qz)
                    known=(self.refScale.get(a,1.0)*r,rel)
                    step=(float(r),float(rel))
                except ValueError:
                    known=None
        mon=self.refMonitorChange(a,b)
        choice=None if patch is None else reflectivity.patch_choice(
            patch,known,mon,auto=self.prefs['patch_auto_known_ratio'],
            threshold=self.prefs['patch_threshold_percent']/100.0)
        prior=prior_in=None      # #395: the foils' ratio combined with the joint fit's factor
        if (step is not None and patch is not None and getattr(self,'refFoilPriorUsed',False)
                and self.refActiveMethod()!='legacy' and not note.startswith('joint fit impossible')):
            prior_in=(step[0],step[1],mon)
            prior=reflectivity.foil_prior(patch,known,mon)
            if prior['use'] and choice is not None:
                choice=dict(choice,use=False,why='the foil prior is combined with the fit (fit weight %.2f); '
                            'tick to use the foils alone' % prior['w'])
        checks=self.refJoinChecks(a,b,patch,known,mon,pa,pb)
        return dict(join=j,a=a,b=b,patch=patch,known=known,monitor=mon,choice=choice,note=note,checks=checks,
                    prior=prior,prior_in=prior_in)

    def refJoinChecks(self,a,b,patch,known,mon,pa,pb):
        """#231 (the core is lss_core.joinchecks, #230): checks of the join of
        scans a and b that report and change nothing. The slope change across
        the join (both scans' overlap in ln R, a slope change for the later
        scan); the slit blades that moved; and, where the truth is known (the
        calibrated foils, or the same absorber), the step error ln(fitted /
        truth), its pull, and whether it is about -ln(Monc/Monp) (P29).
        A dict of plain numbers, kept with the join's row."""
        import math
        from lss_core import joinchecks as jc, patching
        out=dict(q=None,slits=[],monitor=None if mon is None else float(mon),truth=None,step=None,z=None,
                 p29=None,slope_z=None,slope_flagged=False,moved={})
        try:
            da,db=np.atleast_2d(self.scanqzframe[a]),np.atleast_2d(self.scanqzframe[b])
            out['q']=[float(db[:,0].min()),float(da[:,0].max())]
            sl=jc.slope_change(patching.Scan(da[:,0],da[:,1],da[:,2]),patching.Scan(db[:,0],db[:,1],db[:,2]))
            if sl is not None and np.isfinite(sl.z):
                out['slope_z'],out['slope_flagged']=float(sl.z),bool(sl.flagged)
            slits=jc.slit_changes(pa,pb)
            out['slits']=sorted({k[:2] for k in slits})
            out['moved']={k:float(v) for k,v in jc.sample_moves(pa,pb).items()}     # #375: the beam on another spot
            truth,trel=None,0.0
            if known is not None:
                truth,trel,out['truth']=float(known[0]),float(known[1]),'foils'
            elif pa.get('Absorber') is not None and pa.get('Absorber')==pb.get('Absorber'):
                truth,out['truth']=float(self.refScale.get(a,1.0)),'same absorber'
            if patch is not None and truth and patch[0]>0 and truth>0:
                out['step']=float(math.log(patch[0]/truth))
                err=math.hypot(abs(patch[1]/patch[0]),trel)
                out['z']=float(out['step']/err) if err>0 else None
            p29=jc.p29_join(out['step'],mon,slits)
            out['p29']=None if p29 is None else bool(p29)
        except Exception:                      # a check never stops the patch
            self.log.info('Ref Patch join checks of scans %s and %s failed',a,b,exc_info=True)
        return out

    @staticmethod
    def refCheckTags(ck):
        """[(short tag, why)] of a join's checks (refJoinChecks): the tag goes in
        the join table's Note, the why in its tooltip (rule 9)."""
        out=[]
        if not ck:
            return out
        if ck.get('p29'):
            out.append(('P29: the monitor\'s step',
                        'Slits %s moved between the scans and Monc/Monp changed x%.2f; the fitted step is %+.0f %% '
                        'off the %s, about -ln(Monc/Monp): Monc missed part of the beam the slits added '
                        '(PHYSICS_ISSUES P29). The free factor absorbs it, so the curve is right; do not trust the '
                        'foils across this join, nor compare across these slit settings without a join.'
                        % (', '.join(ck.get('slits') or []) or '?',ck['monitor'],100*ck['step'],ck['truth'])))
        elif ck.get('z') is not None and abs(ck['z'])>3:
            out.append(('step %+.0f %% off the %s' % (100*ck['step'],ck['truth']),
                        'The fitted step is %+.1f errors from the %s (%+.1f %%) and is not the monitor\'s (P29: '
                        'Monc/Monp %s). Something changed between the scans that the %s do not know: look at the '
                        'join.' % (ck['z'],ck['truth'],100*ck['step'],
                                   'x%.2f' % ck['monitor'] if ck.get('monitor') else 'unknown',
                                   'foils' if ck['truth']=='foils' else 'absorbers')))
        if ck.get('slope_flagged'):
            out.append(('slope changes (z %+.1f)' % ck['slope_z'],
                        'The two scans\' overlap points need different slopes in ln R (z %+.1f; flagged from |z| 3, '
                        'lss_core.joinchecks.slope_change): the sample, the beam on it or the background changed '
                        'between the scans, which no factor can absorb. On the owner\'s later beamtimes such joins '
                        'carried the misses (DATA_NEEDS 17c). Marked on the Reflectivity plot.' % ck['slope_z']))
        if ck.get('moved'):
            moves=', '.join('%s %+.3g' % kv for kv in sorted(ck['moved'].items()))
            out.append(('sample moved',
                        'The sample moved between the scans (%s; mm, Tilt in degrees): the beam is on another, less '
                        'dosed spot (#375). The fitted factor measures a level change between the spots; a change of '
                        'shape it cannot absorb, which the slope check looks for. Sample_H is not counted: it '
                        'follows the angle at every join.' % moves))
        return out

    def refPreviewFactor(self):
        """The factor the join on show will use when it is fitted (None: the
        legacy preview's own, as before 2026-11-22)."""
        info=self.refInfoShown
        if self.refActiveMethod()=='legacy' or not info or info.get('patch') is None:
            return None
        pr=info.get('prior')
        return pr['factor'][0] if pr and pr['use'] else info['patch'][0]

    def refShowKnown(self):
        """Set the patch window's known-ratio box for the join on show;
        returns the factor to preview with (None: the fitted one)."""
        info=self.refJoinInfo()
        self.refInfoShown=info
        box,lab=self.uirefpatch.knownRatioCheckBox,self.uirefpatch.knownRatioLabel
        c=info['choice']
        use=False
        if c is None or info['known'] is None:
            box.setEnabled(False)
            lab.setText('')
            box.setToolTip('Known absorber ratio: '+(c['why'] if c else 'no fitted factor here')+'.')
        else:
            box.setEnabled(True)
            use=self.refKnownOverride.get(info['join'],c['use'])
            fit,kn=100*c['patch_rel'],100*c['known_rel']
            lab.setText(('fit +/-%.1f%%, foils +/-%.1f%%' % (fit,kn))+(' - try known ratio' if c['suggest'] and not use else ''))
            lab.setToolTip('Relative error of the fitted patch factor and of the ratio of the calibrated foils '
                           '(%.4g) for this join' % info['known'][0])
            box.setToolTip('Use the absorber ratio of the calibrated foils instead of the fitted factor. '
                           +('Chosen automatically (File > Preferences). ' if c['use'] else '')+c['why']+'.')
        box.blockSignals(True)
        box.setChecked(bool(use))
        box.blockSignals(False)
        return info['known'][0] if use else None

    def pilRefPatchKnownToggled(self,on):
        if self.refPatchClosed():
            return
        self.refKnownOverride[self.pilreforder]=bool(on)
        self.pilRefPatchPlot()
        
    def pilRefSameScan(self):
        Dialog=QDialog(self)
        self.uirefpatchsamescan=uic.loadUi(resource('refpatchsamescan.ui'), Dialog)
        self.uirefpatchsamescan.show()
        self.placeOverSpecPlot(Dialog,(960,760))   # #428, as the Ref Patch window
        self.pilrefsamescanorder=0
        self.uirefpatchsamescan.dropPushButton.clicked.connect(self.pilRefSSDrop)
        self.uirefpatchsamescan.mergePushButton.clicked.connect(self.pilRefSSMerge)
        self.uirefpatchsamescan.mergePushButton.setToolTip(
            'Merge these repeats into one scan: their counts and monitors are summed point by point and '
            'divided once (ΣN/ΣM, F81), so each repeat weighs by its monitor, the most likely common '
            'reflectivity. With equal monitors this is the plain average. The old average of the '
            'normalised repeats is a preference (repeats_legacy_average).')
        self.uirefpatchsamescan.nextPushButton.clicked.connect(self.pilRefSSNext)
        self.refSameEnded=False
        Dialog.finished.connect(lambda result,d=Dialog: self.pilRefSameScanFinished(d))
        self.pilRefSameScanPlot()

    def pilRefSameScanFinished(self,dialog):
        """The identical-scans window closed before its Finish: the Ref Patch
        stops, and says so (F96, as the patch window's Cancel)."""
        if dialog is not getattr(self,'uirefpatchsamescan',None) or getattr(self,'refSameEnded',True):
            return
        self.refSameEnded=True
        self.refRestorePrevious()
        self.notify('Ref Patch cancelled in the identical-scans window: the Reflectivity tab is unchanged. '
                    'Press Ref Patch to start again.',title='Ref Patch',level='warning')
    
    def pilRefSameScanPlot(self):  
        if self.pilrefsamescanorder==len(self.pilrefsamescannum):
            self.pilrefsort=list(self.sortedScans(self.scanqzframe, mtype='qz'))
            self.refSameEnded=True
            self.uirefpatchsamescan.close()
            if len(self.pilrefsort)==0:
                self.messageBox('All scans were dropped; there is no reflectivity to patch.')
            elif len(self.pilrefsort)==1:   # one scan left: nothing to patch, use it as it is
                self.refShowPatched(list(np.atleast_2d(self.scanqzframe[self.pilrefsort[0]])))
                self.ui.PlotWidget.setCurrentWidget(self.ui.refTab)
                self.updateRefDataList()
            else:
                self.pilRefPatch()
        else:
            self.uirefpatchsamescan.Label.setText('Identical Reflectivity Scans: '+listText(np.sort(self.pilrefsamescannum[self.pilrefsamescanorder])))
            if self.pilrefsamescanorder==len(self.pilrefsamescannum)-1:
                self.uirefpatchsamescan.nextPushButton.setText('Finish!') 
            self.uirefpatchsamescan.plotWidget.canvas.ax.clear()
            self.uirefpatchsamescan.plotWidget.canvas.ax.set_xlabel(r'$Q_z$'+' '+r'$[\AA^{-1}]$')
            self.uirefpatchsamescan.plotWidget.canvas.ax.set_ylabel('Reflectivity')
            ax=self.uirefpatchsamescan.plotWidget.canvas.ax
            for i,n in enumerate(self.pilrefsamescannum[self.pilrefsamescanorder]):
                f=self.scanqzframe[n]
                V.points(ax,f[:,0],f[:,1],f[:,2],k=i,label='#'+str(n),joined=True)
            V.legend(ax)
            self.uirefpatchsamescan.plotWidget.canvas.draw()

    def pilRefSSDrop(self):
        group=self.pilrefsamescannum[self.pilrefsamescanorder]
        try:
            dropnumbers=[int(t) for t in str(self.uirefpatchsamescan.dropLineEdit.text()).split(',')]
        except ValueError:
            self.messageBox('Please enter the scan numbers to drop, separated by commas, e.g. "12,14".')
            return
        unknown=[n for n in dropnumbers if n not in group]
        if unknown:
            self.messageBox('Scan(s) '+listText(unknown)+' are not in this group of identical scans ('+listText(group)+').')
            return
        for n in dropnumbers:
            self.scanqzframe.pop(n,None)
            group.remove(n)
            self.refDroppedScans.append(n)
        self.pilRefSameScanPlot()

    def pilRefSSMerge(self):
        """Merge the repeats on show: counts and monitors summed point by point,
        then normalised once, ΣN/ΣM (F81, owner 2026-11-23: "have reader handle
        summing the ROIs"); the legacy mean of the per-monitor curves with the
        preference 'repeats_legacy_average' (lss_core.reflectivity.merge_identical)."""
        group=list(self.pilrefsamescannum[self.pilrefsamescanorder])
        if len(group)<2:
            self.messageBox('There is nothing to merge: fewer than two scans are left in this group.')
            return
        legacy=self.repeatsLegacy()
        mons=getattr(self,'scanqzmon',{})
        if not legacy and any(len(mons.get(k,[]))!=len(self.scanqzframe[k]) for k in group):
            legacy=True          # cannot happen through the window; kept safe
            self.notify('The monitors of these repeats are not known point by point: they are averaged instead.')
        reflectivity.merge_identical(self.scanqzframe,group,None if legacy else mons)
        self.refRepeatsUsed='mean' if legacy else 'monitors'
        self.refMerged.append(group)
        self.pilrefsamescannum[self.pilrefsamescanorder]=[group[0]]
        self.pilRefSameScanPlot()

    def pilRefSSNext(self):
        self.pilrefsamescanorder=self.pilrefsamescanorder+1 
        self.pilRefSameScanPlot()
    
    def pilRefPatchPlot(self):
        if self.pilreforder==len(self.pilrefsort)-1:
            self.refPatchEnd()
            self.refResultJoins=list(self.refJoins)   # the join table, kept with the result (F96)
            self.refJoinCheckReport()                 # #231: P29 and slope checks, one message
            self.refRecordMask()                      # F92: the drops kept as the mask
            self.refShowPatched(self.refOutputData(list(self.pilrefdata)))   # #379: the stitched output by default
            self.ui.PlotWidget.setCurrentWidget(self.ui.refTab)
          #  print self.pilrefdata
            self.updateRefDataList()
        elif self.pilreforder==0:
            if self.pilreforder==len(self.pilrefsort)-2:
                self.uirefpatch.nextPushButton.setText('Finish!')
            self.uirefpatch.Label.setText('Reflectivity Patch between Scans '+str(self.pilrefsort[self.pilreforder])+' and '+str(self.pilrefsort[self.pilreforder+1]))
            if self.scanqzframe[self.pilrefsort[self.pilreforder]][-1][0]<self.scanqzframe[self.pilrefsort[self.pilreforder+1]][0][0]:
                self.messageBox('Warning: no overlap qz between slected frames from scan '+str(self.pilrefsort[self.pilreforder])+' and '+str(self.pilrefsort[self.pilreforder+1])+'!!!')
                self.refPatchEnd(finished=False)
            else:
               #print self.scanqzframe[self.pilrefsort[self.pilreforder]],self.scanqzframe[self.pilrefsort[self.pilreforder+1]]
                try:
                    fac,xmin,xmax,ymin,ymax=self.oneDjoin(self.scanqzframe[self.pilrefsort[self.pilreforder]],self.scanqzframe[self.pilrefsort[self.pilreforder+1]],mtype='fac')
                except:
                    self.messageBox('Warning: Scan ' + str(self.pilrefsort[self.pilreforder]) + ' or ' + str(self.pilrefsort[self.pilreforder+1]) + ' does not have enough points for patching!')
                    self.refPatchEnd(finished=False)
                    return

                #print self.scanqzframe[self.pilrefsort[self.pilreforder]],self.scanqzframe[self.pilrefsort[self.pilreforder+1]]                
                kfac=self.refShowKnown()
                if kfac is None:
                    kfac=self.refPreviewFactor()
                if kfac is not None and fac:     # preview with the known ratio or the joint fit's factor
                    ymin,ymax=min(ymin,ymin*kfac/fac),max(ymax,ymax*kfac/fac)
                    fac=kfac
                self.refPatchDrawJoin(self.scanqzframe[self.pilrefsort[self.pilreforder]],'#'+str(self.pilrefsort[self.pilreforder]),fac,xmin,xmax,ymin,ymax)
                self.updateRefJoinTable()
        else:
            if self.pilreforder==len(self.pilrefsort)-2:
                self.uirefpatch.nextPushButton.setText('Finish!')
            self.uirefpatch.Label.setText('Reflectivity Patch between Scans '+str(self.pilrefsort[self.pilreforder])+' and '+str(self.pilrefsort[self.pilreforder+1]))
            if self.scanqzframe[self.pilrefsort[self.pilreforder]][-1][0]<self.scanqzframe[self.pilrefsort[self.pilreforder+1]][0][0]:
                self.messageBox('Warning: no overlap qz between slected frames from scan '+str(self.pilrefsort[self.pilreforder])+' and '+str(self.pilrefsort[self.pilreforder+1])+'!!!')
            else:
                try:
                    fac,xmin,xmax,ymin,ymax=self.oneDjoin(self.pilrefdata,self.scanqzframe[self.pilrefsort[self.pilreforder+1]],mtype='fac')
                except:
                    self.messageBox('Warning: Scan ' + str(self.pilrefsort[self.pilreforder]) + ' or ' + str(self.pilrefsort[self.pilreforder+1]) + ' does not have enough points for patching!')
                    self.refPatchEnd(finished=False)
                    return
                kfac=self.refShowKnown()
                if kfac is None:
                    kfac=self.refPreviewFactor()
                if kfac is not None and fac:     # preview with the known ratio or the joint fit's factor
                    ymin,ymax=min(ymin,ymin*kfac/fac),max(ymax,ymax*kfac/fac)
                    fac=kfac
                self.refPatchDrawJoin(self.pilrefdata,'#'+str(self.pilrefsort[self.pilreforder]),fac,xmin,xmax,ymin,ymax)
                self.updateRefJoinTable()
    
    def refPatchDrawJoin(self,old,old_label,fac,xmin,xmax,ymin,ymax):
        """The join on show in the Ref Patch window (one drawing for the first join and the later ones): the old curve
        (the first scan, or the patched-so-far data) in the scan colour of its position in the patch order, the new scan
        times fac in the next colour (so each scan has the colour here that it has in the Reflectivity tab), the index
        numbers, the masked points, the joint fit and the limits. Drawing only."""
        ax=self.uirefpatch.plotWidget.canvas.ax
        new=self.scanqzframe[self.pilrefsort[self.pilreforder+1]]
        p=self.pilreforder
        ax.clear()
        ax.set_xlabel(r'$Q_z$'+' '+r'$[\AA^{-1}]$')
        ax.set_ylabel('Reflectivity')
        V.points(ax,old[:,0],old[:,1],old[:,2],k=p,label=old_label,joined=True)
        V.points(ax,new[:,0],new[:,1]*fac,new[:,2]*fac,k=p+1,label='#'+str(self.pilrefsort[p+1]),joined=True)
        k=np.flatnonzero(old[:,0]>=xmin)   # F113: index numbers placed in points, crowded ones hidden at each draw
        index_labels(ax,old[k,0],old[k,1],[int(j)-len(old) for j in k],color='b',where='upper right')
        k=np.flatnonzero(new[:,0]<=xmax)
        index_labels(ax,new[k,0],new[k,1]*fac,[int(j) for j in k],color='r',where='lower left')
        self.refDrawMasked(ax,fac)
        self.refDrawJoinFit(ax)   # F74: the fit and its residuals
        V.legend(ax)
        ax.set_xlim(xmin,xmax)
        ax.set_ylim(ymin,ymax)
        self.uirefpatch.plotWidget.canvas.draw()

    def pilRefPatchDrop(self):
        if self.pilreforder>=len(self.pilrefsort)-1:     # no join left (found by the crash sweep, 2026-11-23)
            self.notify('Every join is done: there is no next scan to drop points from.',title='Ref Patch')
            return
        if self.refPatchClosed():
            return
        try:
            dropnumbers=[int(t) for t in str(self.uirefpatch.dropLineEdit.text()).split(',')]
        except ValueError:
            self.messageBox('Please input the number of points which you like to drop in the format of "-1, 0 "!')
            return
        new=self.scanqzframe[self.pilrefsort[self.pilreforder+1]]
        old=self.scanqzframe[self.pilrefsort[0]] if self.pilreforder==0 else self.pilrefdata
        try:   # all or nothing: an index out of range drops nothing
            old2,new2=reflectivity.apply_drops(old,new,dropnumbers)
        except IndexError:
            self.messageBox('Point '+listText([d for d in dropnumbers if not -len(old)<=d<len(new)] or dropnumbers)+' does not exist; nothing was dropped.')
            return
        self.refHistory.append(self.refSnapshot())     # Back undoes this drop (F96)
        self.scanqzframe[self.pilrefsort[self.pilreforder+1]]=new2
        if self.pilreforder==0:
            self.scanqzframe[self.pilrefsort[0]]=old2
        else:
            self.pilrefdata=old2
        self.refDrops.setdefault(self.pilreforder,[]).append(dropnumbers)
        self.pilRefPatchPlot()

    def pilRefPatchNext(self):
        if self.pilreforder>=len(self.pilrefsort)-1:
            return
        old=self.scanqzframe[self.pilrefsort[0]] if self.pilreforder==0 else self.pilrefdata
        new=self.scanqzframe[self.pilrefsort[self.pilreforder+1]]
        if np.atleast_2d(old)[-1][0]<np.atleast_2d(new)[0][0]:   # hand-off trap T11
            self.messageBox('Scans '+str(self.pilrefsort[self.pilreforder])+' and '+str(self.pilrefsort[self.pilreforder+1])+' do not overlap in Qz; they cannot be patched. Select frames that overlap.')
            return
        if self.refPatchClosed():
            return
        info=self.refInfoShown
        if info is None or info['join']!=self.pilreforder or self.refActiveMethod()!='legacy':
            info=self.refJoinInfo()     # the joint fit: always on the data as they are now (drops)
        self.refHistory.append(self.refSnapshot())     # Back returns to this join as it is now (F96)
        a,b=self.pilrefsort[self.pilreforder],self.pilrefsort[self.pilreforder+1]
        factor=None
        if info['known'] is not None and self.uirefpatch.knownRatioCheckBox.isChecked():
            k,rel=info['known']
            factor=(k,k*rel)
            self.refFactors[self.pilreforder]=factor
            fit=info['patch']
            self.notify('Scans %d and %d: known absorber ratio %.4g +/- %.1f%% used instead of the fitted %s.'
                        % (a,b,k,100*rel,'%.4g +/- %.1f%%' % (fit[0],100*abs(fit[1]/fit[0])) if fit else 'factor'),
                        title='Ref Patch',level='info')
        else:
            self.refFactors.pop(self.pilreforder,None)
            if self.refActiveMethod()!='legacy' and info['patch'] is not None:
                factor=info['patch']       # the joint fit's factor (the legacy one is fitted by join itself)
                pr=info.get('prior')
                if pr and pr['use']:
                    factor=pr['factor']    # with the foil prior (#395)
                if 'legacy fit used' in info.get('note',''):
                    self.notify('Scans %d and %d: %s.' % (a,b,info['note']),title='Ref Patch',level='warning')
        if not hasattr(self,'refStepTerms'):
            self.refStepTerms={}
        self.refStepTerms.pop(self.pilreforder,None)
        if factor is not None and getattr(self,'refBetweenScansUsed',False) and self.refActiveMethod()!='legacy':
            x=self.refStepTerm(self.pilreforder)
            if x:                     # #375: the step between the scans, in the factor's error only
                self.refStepTerms[self.pilreforder]=x
                factor=reflectivity.with_step_term(factor,x)
        if factor is not None:
            self.pilrefdata=stitching.join(old,new,mtype='merge',factor=factor)
        elif self.pilreforder==0:
            self.pilrefdata=self.oneDjoin(self.scanqzframe[self.pilrefsort[self.pilreforder]],self.scanqzframe[self.pilrefsort[self.pilreforder+1]],mtype='merge')
        else:
            self.pilrefdata=self.oneDjoin(self.pilrefdata,self.scanqzframe[self.pilrefsort[self.pilreforder+1]],mtype='merge')
        used=factor[0] if factor is not None else (info['patch'][0] if info['patch'] else 1.0)
        self.refScale[b]=used     # fitted against the curve joined so far: already relative to the first scan
        if info.get('prior_in') is not None:
            self.refPriors[self.pilreforder]=info['prior_in']
        else:
            self.refPriors.pop(self.pilreforder,None)
        self.refJoins.append(self.refJoinRow(info,factor if factor is not None else
                                             ((used,info['patch'][1]) if info['patch'] else None)))
        self.pilreforder=self.pilreforder+1
        self.pilRefPatchPlot()
        
     
    def refStepTerm(self,j):
        """The between-scan step error X of join ``j`` (patching.between_scan_term, #375): from the later scan's
        first Qz and the minutes between the overlap points, as Experiment.reflectivity(between_scans=True) makes
        them (patching.join_minutes on the unscaled scans and each row's point)."""
        from lss_core import patching
        order=list(self.refPatchOrder)
        # the rows the drops so far keep, as a mask of them would (#520: as Experiment.reflectivity reads them)
        inp,pts=reflectivity.without_dropped(self.refPatchInput,order[:j+2],getattr(self,'refPatchPoints',None) or {},
                                             {k:v for k,v in (getattr(self,'refDrops',None) or {}).items() if k<=j})
        try:
            mins=patching.join_minutes({k:inp[k] for k in order[j:j+2]},order[j:j+2],
                                       pts or {},
                                       lambda k:self.scanTimes(k).start)[0]
        except Exception:
            mins=None
        q_lo=float(np.min(np.atleast_2d(np.asarray(inp[order[j+1]],float))[:,0]))
        from lss_core import joinchecks as jc
        return patching.between_scan_term(q_lo,mins,moved=self.refJoinMoved(order[j],order[j+1]),
                                          slope=jc.slope_flagged(inp[order[j]],inp[order[j+1]]))

    def refJoinMoved(self,a,b):
        """Whether the sample moved between scans a and b (joinchecks.sample_moved; None not known, #375)."""
        from lss_core import joinchecks as jc
        return jc.sample_moved(self.specPar.get(a,{}),self.specPar.get(b,{}))

    def addRefFiles(self):
        f=QFileDialog.getOpenFileNames(caption='Select Multiple Files to import', directory=self.directory, filter='Ref Files (*_ref.txt;*.ref*;*_rrf.txt)')[0]
        self.reffiles=self.reffiles+list(map(str, f))
        self.reffnames=[]
        self.ui.refRefFileListWidget.clear()
        for i in range(len(self.reffiles)):
            s=str(self.reffiles[i])
            self.reffnames.append(s[s.rfind('/')+1:])
            self.ui.refRefFileListWidget.addItem('#'+str(i+1)+'\t'+self.reffnames[i])

    def removeRefFiles(self):
        items=self.ui.refRefFileListWidget.selectedItems()
        #print items
        for item in items:
            #print self.reffiles, item
            #print self.ui.refRefFileListWidget.row(item)
            self.reffnames.pop(self.ui.refRefFileListWidget.row(item))
            self.reffiles.pop(self.ui.refRefFileListWidget.row(item))
            #self.ui.refRefFileListWidget.takeItem(self.ui.refRefFileListWidget.row(item))
        self.ui.refRefFileListWidget.clear()
        for i in range(len(self.reffnames)):
            self.ui.refRefFileListWidget.addItem('#'+str(i+1)+'\t'+self.reffnames[i])
    
    def updateSelectedRefFiles(self):
        selectedreffiles=self.ui.refRefFileListWidget.selectedItems()
        self.selectedreffiles_rows=[]
        for item in selectedreffiles:
            self.selectedreffiles_rows.append(self.ui.refRefFileListWidget.row(item))
        self.updateRefPlotData()

        
    def updateRefPlotData(self):
        self.refDoubtQcCheck()          # #621: a Qc changed after the patch is judged again by the monitor rule
        self.ui.refRefDataPlotwidget.canvas.ax.clear()
        self.ui.refNormRefListWidget.clear()
        self.ui.refRefDataPlotwidget.canvas.ax.set_xlabel(r'$Q_z$'+' '+r'$[\AA^{-1}]$')
        self.ui.refRefDataPlotwidget.canvas.ax.set_ylabel('Reflectivity')
        self.refQc=float(self.ui.refQcLineEdit.text())
        self.refQoff=float(self.ui.refQoffLineEdit.text())
        #print self.refpatchindex
        if len(self.refData)!=0:
            data=np.array(self.refData)
            if self.refpatchindex==0:
                self.refInfoNew=[self.refInfo[i] for i in np.argsort(data[:,0])]
                data=data[np.argsort(data[:,0])]
            qz0=data[:,0].copy()     # before Qoff and Qz^2: what the F95 marks are matched on
            refnorm=1.0          # what the curve is divided by, for the masked points drawn apart (F92)
            if data[0,0]<self.refQc:
                norm=np.max(data[np.where(data[:,0]<self.refQc)][:,1]) #use the max intensity for the q below qc as the normalization factor.
                refnorm=norm
                
                #norm=data[0,1]
                #normerr=data[0,2]
                normerr=0
                data[:,1]=data[:,1]/norm
                data[:,2]=np.sqrt(data[:,2]**2/norm**2+normerr**2*data[:,1]**2/norm**2)
                perErr=data[:,2]*100.0/data[:,1]
                if self.refpatchindex==0:
                    self.ui.refNormRefListWidget.addItem('Q\tRef\tRef_Err\t%Err\t#S')
                    for i in range(len(data[:,0])):
                        self.ui.refNormRefListWidget.addItem('%.4f'%data[i,0]+'\t'+'%.4e'%data[i,1]+'\t'+'%.4e'%data[i,2]+'\t'+'%.4f'%perErr[i]+'\t'+self.refInfoNew[i])
                else:
                    self.ui.refNormRefListWidget.addItem('Q\tRef\tRef_Err\t%Err')
                    for i in range(len(data[:,0])):
                        self.ui.refNormRefListWidget.addItem('%.4f'%data[i,0]+'\t'+'%.4e'%data[i,1]+'\t'+'%.4e'%data[i,2]+'\t'+'%.4f'%perErr[i])
            if self.ui.refNormFacCheckBox.checkState()>0:
                norm=float(self.ui.refNormLineEdit.text())
                refnorm=refnorm*norm
                #normerr=np.sqrt(norm)
                data[:,1]=data[:,1]/norm
                data[:,2]=data[:,2]/norm                
                #data[:,2]=np.sqrt(data[:,2]**2/norm**2+normerr**2*data[:,1]**2/norm**4)
                perErr=data[:,2]*100.0/data[:,1]
                if self.refpatchindex==0:
                    self.ui.refNormRefListWidget.addItem('Q\tRef\tRef_Err\t%Err\t#S')
                    for i in range(len(data[:,0])):
                        self.ui.refNormRefListWidget.addItem('%.4f'%data[i,0]+'\t'+'%.4e'%data[i,1]+'\t'+'%.4e'%data[i,2]+'\t'+'%.4f'%perErr[i]+'\t'+self.refInfoNew[i])
                else:
                    self.ui.refNormRefListWidget.addItem('Q\tRef\tRef_Err\t%Err')
                    for i in range(len(data[:,0])):
                        self.ui.refNormRefListWidget.addItem('%.4f'%data[i,0]+'\t'+'%.4e'%data[i,1]+'\t'+'%.4e'%data[i,2]+'\t'+'%.4f'%perErr[i])        
            self.normRefData=data[np.argsort(data[:,0])]
            outcd=self.refOutputShown()
            if outcd is not None:      # #379: the file's numbers are the output's, √diag C after the normalisation
                from lss_core import covariance_export as ce
                nf=float(self.ui.refNormLineEdit.text()) if self.ui.refNormFacCheckBox.checkState()>0 else None
                self.normRefData=ce.finish(outcd,self.refQc,self.refQoff,nf,False)[0].array()
            # R/R_F of this curve, made whether or not R/RF is ticked: Export always writes both _ref.txt and
            # _rrf.txt (owner, 2026-11-26). The arithmetic of the ticked case, unchanged: Qz + Qoff, then / R_F
            if self.ui.refRRFCheckBox.checkState()!=0:
                self.ui.refRefDataPlotwidget.canvas.ax.set_ylabel('R/RF')
                data[:,0]=data[:,0]+self.refQoff
                rf=self.refRF(data[:,0])             # #864: sharp, or smeared by σ_Q when asked
                data[:,1]=data[:,1]/rf
                data[:,2]=data[:,2]/rf
                self.RrfData=data.copy()   # the Qz^2 option below must only change what is plotted
            else:
                rrf=data.copy()            # the curve on show stays R; its R/R_F is kept for Export
                try:
                    with np.errstate(divide='ignore',invalid='ignore'):
                        rrf[:,0]=rrf[:,0]+self.refQoff
                        rf=self.refRF(rrf[:,0])
                        rrf[:,1]=rrf[:,1]/rf
                        rrf[:,2]=rrf[:,2]/rf
                    self.RrfData=rrf
                except Exception:          # never an earlier curve's R/R_F (release push, 2026-11-26)
                    self.RrfData=None
            if outcd is not None:
                self.RrfData=ce.finish(outcd,self.refQc,self.refQoff,nf,True,rf_smear=self.refRfSmear())[1].array()
            if self.ui.refQzSqrCheckBox.checkState()!=0:
                self.ui.refRefDataPlotwidget.canvas.ax.set_xlabel('Qz^2')
                data[:,0]=data[:,0]**2
            ax=self.ui.refRefDataPlotwidget.canvas.ax
            logy=self.ui.refLogYCheckBox.checkState()!=0
            order=self.refScanOrder()
            if len(data[0])!=3:  #for pilatus single scan data with left and right background
                V.points(ax,data[:,0],data[:,3],data[:,4],k=0,label='s',log=logy)
                V.points(ax,data[:,0],data[:,5],k=1,label='lb',joined=True,log=logy,markers=False)
                V.points(ax,data[:,0],data[:,6],k=2,label='rb',joined=True,log=logy,markers=False)
            else:
                V.by_scan(ax,data[:,0],data[:,1],data[:,2],self.refPointScans(qz0),order,label='#0',log=logy)
            self.drawRefFlags(self.ui.refRefDataPlotwidget.canvas.ax,qz0,data[:,0],data[:,1] if len(data[0])==3 else data[:,3])
            self.drawRefMasked(self.ui.refRefDataPlotwidget.canvas.ax,refnorm)
        else:
            print ('no current ref data to plot')
     #plot selected ref files
        if  len(self.selectedreffiles_rows)!=0:
            for i in range(len(self.selectedreffiles_rows)):
                data1=np.loadtxt(str(self.reffiles[self.selectedreffiles_rows[i]]), comments='#')
                if self.ui.refRRFCheckBox.checkState()!=0:
                    self.ui.refRefDataPlotwidget.canvas.ax.set_ylabel('R/RF')
                    if str(self.reffiles[self.selectedreffiles_rows[i]]).split('_')[-1]!='rrf.txt':
                        data1[:,0]=data1[:,0]+self.refQoff
                        data1[:,1]=data1[:,1]/self.fresnel(data1[:,0],self.refQc)
                        data1[:,2]=data1[:,2]/self.fresnel(data1[:,0],self.refQc)
                if self.ui.refQzSqrCheckBox.checkState()!=0:
                    self.ui.refRefDataPlotwidget.canvas.ax.set_xlabel('Qz^2')
                    data1[:,0]=data1[:,0]**2
                V.points(self.ui.refRefDataPlotwidget.canvas.ax,data1[:,0],data1[:,1],data1[:,2],k=len(self.ui.refRefDataPlotwidget.canvas.ax.containers),label='#'+str(self.selectedreffiles_rows[i]+1),log=self.ui.refLogYCheckBox.checkState()!=0)
        # done
        if self.ui.refLogYCheckBox.checkState()!=0:
            self.ui.refRefDataPlotwidget.canvas.ax.set_yscale('log')
        else:
            self.ui.refRefDataPlotwidget.canvas.ax.set_yscale('linear')
        if self.ui.refLegendCheckBox.checkState()!=0:
            V.legend(self.ui.refRefDataPlotwidget.canvas.ax,loc=self.ui.refLegendLocComboBox.currentIndex()+1)
        try:
            self.ui.refRefDataPlotwidget.canvas.ax.set_title('File: '+self.specFileName+' S# '+listText(self.refResultScans()))
        except:
            pass
        self.ui.refRefDataPlotwidget.canvas.draw()
        self.saveTemData()
        self.updateRefProvenance()      # F96: how the result on show was made

    def saveRefData(self):
        self.refWaitForErrors()              # #374: the file gets the bootstrap's error bars
        if self.det!='Pilatus' or len(self.refData)==0 or getattr(self,'normRefData',None) is None:
            self.messageBox('There is no reflectivity data to save yet')
            return
        # F105 (owner, Q-REF-6): a name proposed from the sample and the scans, in the folder of the last Export
        self.saveFileName=QFileDialog.getSaveFileName(caption='Export Reflectivity (the name gets _ref.txt, _rrf.txt)',
                                                      directory=self.exportProposal())[0]
        if not self.saveFileName:
            return   #dialog cancelled
        self.saveFileName=self.exportStem(self.saveFileName,('_ref.txt','_rrf.txt'))   # a name given with an ending
        self.setPreference('export_folder',os.path.dirname(os.path.abspath(self.saveFileName)))
        if self.det=='Pilatus':
            # #286: the result on show is saved to the workbook first, then the files are written from that
            # saved row by lss_core.export (Qz, R, dR: a one-scan patch's extra columns are left out, as before),
            # and the export is recorded in the workbook. _ref.txt and _rrf.txt always (owner, 2026-11-26).
            from lss_core import export as exportmod
            rec,wb=self.refExportRecord()
            formats=['ref','rrf']+(['ort'] if self.refOrsoCheckBox.isChecked() else [])     # F25, #148
            done=exportmod.export(rec,self.saveFileName,formats,self.exportOptions(),getattr(self,'specFileName',None))
            missing='. '.join('No %s: %s' % (exportmod.FORMATS[f][0],why) for f,why in done.missing)
            self.exportNotice(done.files,done.replaced,missing)
            self.recordExport(wb,rec,done)
            if self.refCovarianceCheckBox.isChecked():
                self.saveRefCovariance(self.saveFileName)
            if self.refLegacyCheckBox.isChecked():
                self.saveRefLegacy(self.saveFileName)
            self.scriptLine(self.reflectivityScript(self.saveFileName))

    def setRefQc(self,qc,name=''):
        self.ui.refQcLineEdit.setText('%.5f' % qc)
        self.notify('Qc %.5f A^-1%s.' % (qc,' for %s' % name if name else ''),title='Reflectivity',level='info')
        self.refQoffFollowQc()                   # #864: an automatic Qoff, and σ_Q, fitted again at the new Qc
        if len(getattr(self,'refData',[])):
            self.updateRefPlotData()

    def refQcFromDensity(self):
        from PyQt5.QtWidgets import QInputDialog
        from lss_core import fresnel
        text,ok=QInputDialog.getText(self,'Qc from the electron density',
                                     'Electron density of the subphase (e/A3; water 0.334):',text='0.3344')
        if not ok:
            return
        try:
            rho=float(text)
            if not 0<rho<10:
                raise ValueError(text)
        except ValueError:
            self.notify('Qc not set: %r is not an electron density in e/A3.' % text,title='Reflectivity')
            return
        self.setRefQc(fresnel.qc_from_density(rho),'%.4f e/A3' % rho)

    def proposeRefQoff(self):
        """#864: Qoff set now by the way chosen in the box beside it, over a typed value (Manual: nothing is set);
        the box's pick calls refQoffModeChanged, which does this. Kept for scripts and the tests."""
        self.refQoffModeChanged(self.refQoffMode())

    # #429, #864: how Qoff is set by itself (preference 'ref_qoff_method'; 'ref_qoff_mode' until #864)
    REF_QOFF_MODES=(('qres_qoff','Qres and Qoff joint fit'),('edge','Edge fit, sharp'),('smooth','Roughness'),
                    ('informed','Edge fit + SPEC file (not yet)'),('manual','Manual'))
    REF_QOFF_WHAT={'qres_qoff':'Qres and Qoff joint fit','edge':'sharp edge fit','smooth':'roughness'}

    def refQoffMode(self):
        m=self.prefs.get('ref_qoff_method','qres_qoff')
        return m if m in dict(self.REF_QOFF_MODES) else 'qres_qoff'

    def refQoffModeChanged(self,mode):
        """A way picked in the box beside Qoff (#429, #864): kept as the preference, and Qoff set at once by it over
        any typed value (Manual: nothing is set)."""
        self.setPreference('ref_qoff_method',mode)
        if mode=='manual':
            return
        if len(getattr(self,'refData',[]))<5:
            self.notify('Qoff: make a reflectivity first (Ref Patch or Analyze).',title='Reflectivity')
            return
        if self.refAutoProposeQoff(force=True):
            self.updateRefPlotData()

    def refEdgeEnergyBeta(self,qc):
        """(energy in keV, beta) for the Qres and Qoff joint fit (#864): the energy of the reflectivity's first scan
        (10 keV where the SPEC file does not say), and the absorption of the subphase whose Qc is ``qc`` (the Qc
        menu's list, else water's), None outside the absorption table (the fit then takes water's)."""
        from lss_core import absorbers, fresnel
        energy=10.0
        try:
            order=getattr(self,'refPatchOrder',None) or self.refResultScans()
            wl=self.specPar.get(order[0],{}).get('Wavelength') if order else None
            if isinstance(wl,(int,float)) and wl>0:
                energy=float(absorbers.energy_kev(wl))
        except Exception:                        # noqa: BLE001 (the energy of a curve whose scans are gone)
            pass
        sub=next((s for s in fresnel.SUBPHASES if abs(s.qc-qc)<5e-6),fresnel.subphase('water'))
        try:
            return energy,fresnel.subphase_beta(sub,energy)
        except ValueError:
            return energy,None

    @staticmethod
    def refSigmaQUsable(fit):
        """The joint fit's σ_Q can be shown and used: fitted, finite, above 0, and not flagged as not separable
        from the offset (fresnel.QRES_QOFF_REFUSED_BY)."""
        from lss_core import fresnel
        return (fit is not None and getattr(fit,'ok',False) and np.isfinite(getattr(fit,'sigma_q',np.nan))
                and fit.sigma_q>0 and not any(f in fresnel.QRES_QOFF_REFUSED_BY for f in fit.flags))

    def refEdgeFitKey(self):
        """What the edge fit kept as refEdgeFit was made of: the curve on show and the Qc in the field."""
        try:
            d=np.ascontiguousarray(np.asarray(self.refData,dtype=float))
            return (d.shape,hash(d.tobytes()),float(self.ui.refQcLineEdit.text()))
        except (TypeError,ValueError):
            return None

    def refShowSigmaQ(self,fit):
        """#864: the Qz resolution σ_Q of the reflectivity on show beside the Qoff box (a dash where none was
        fitted: the Messages pane says why), kept as refEdgeFit for 'R_F with resolution', the recipe and the
        sidecar (refFitParameters uses it instead of fitting the same edge again)."""
        self.refEdgeFit=fit
        self.refEdgeFitFor=self.refEdgeFitKey() if fit is not None else None
        self.refSigmaQLabelUpdate()

    def refSigmaQLabelUpdate(self):
        """The σQ label: the curve's own σ_Q (a dash where none was fitted), then the run's median at the curve's
        energy (#864, 2026-12-22): '…' while it is being worked out, a dash where no edge of the run read a width
        there."""
        lab=getattr(self,'refSigmaQLabel',None)
        if lab is None:
            return
        fit=getattr(self,'refEdgeFit',None)
        parts=['\u03c3Q %.2e' % fit.sigma_q if self.refSigmaQUsable(fit) else '\u03c3Q \u2013']
        run=self.refRunResNow()
        if run is not None:
            m=run.at(self.refRunEnergy())
            parts.append('run %.2e' % m.sigma_q if m is not None else 'run \u2013')
        elif getattr(self,'refRunTask',None) is not None:
            parts.append('run \u2026')
        shown=[i for i,t in enumerate(parts) if t[-1].isdigit()]
        if shown:                                # the unit once, after the last number shown
            parts[shown[-1]]+=' 1/\u00c5'
        lab.setText(' \u00b7 '.join(parts))

    # #864 (the owner, 2026-12-22: "Add per-run median"): the Qz resolution of the run, the median σ_Q of the Qres and
    # Qoff joint fit over the first scan of every reflectivity series of the SPEC file that crosses the edge
    # (lss_core.qres_run), worked out by itself on a thread after each Ref Patch result (and a new Qc or way), polled
    # by refRunResPoll. Each edge is kept once fitted (qres_run's cache), so a growing file is fitted only where it
    # gained an edge or a point. Shown after the curve's own σ_Q, said in Messages when it changes, and kept in the
    # workbook's Settings (section qres_run: the SPEC file's, not a result's). Cancel in the status bar stops it; the
    # edges fitted are kept for the next time
    REF_RUN_POLL_MS=200
    REF_RUN_LABEL='Qz resolution of the run'
    REF_RUN_THREAD='lss-task-ref-qres-run' # its thread's name: a BackgroundTask's prefix, which the tests wait for

    def refRunReduceArgs(self):
        """What the run's edges are reduced with: the window's settings for any scan (the ROI, the background's
        offset and side, the bad pixels, the low-Qz slit, the error model); a series' own (drops, factors, merges,
        mask, points) are not theirs."""
        u=self.ui
        kw=dict(slit=(int(u.refSlitLineEdit.text().split(',')[0]),int(u.refSlitLineEdit.text().split(',')[1])),
                bg_offset=float(u.refBGOffLineEdit.text()),direction=str(u.refBGDirComboBox.currentText()),
                errors=getattr(self,'refErrorModel',None) or self.errorModel)
        if u.pilLowQzCorCheckBox.checkState()!=0:
            kw['low_qz_slit']=True
        if int(u.pilBPCiteSpinBox.value())!=0:
            kw.update(bad_pixel_iterations=int(u.pilBPCiteSpinBox.value()),bad_pixel_factor=int(u.pilBPCfacSpinBox.value()))
        return kw

    def refRunKey(self):
        """What the run's median is made of: the SPEC file, the Qc in the field and the reduction's settings; None
        where there is none to make (no SPEC file, not a Pilatus file, a field that does not read)."""
        if getattr(self,'det',None)!='Pilatus' or not getattr(self,'specFileName',None):
            return None
        try:
            return (os.path.abspath(self.specFileName),float(self.ui.refQcLineEdit.text()),
                    repr(sorted(self.refRunReduceArgs().items())))
        except (TypeError,ValueError,IndexError):
            return None

    def refRunEnergy(self):
        try:
            return self.refEdgeEnergyBeta(float(self.ui.refQcLineEdit.text()))[0]
        except (TypeError,ValueError):
            return None

    def refRunResNow(self):
        """The run's median for the window as it is now (refRunKey), or None."""
        res=getattr(self,'refRunRes',None)
        return res[1] if res is not None and res[0]==self.refRunKey() else None

    def refRunResStart(self):
        """Work out the run's median on a thread, for refRunKey: not again while one for the same key is under
        way; one for another key is stopped. The edges fitted before, in this window or another, are not fitted
        again (qres_run's cache)."""
        from lss_core import qres_run
        key=self.refRunKey()
        task=getattr(self,'refRunTask',None)
        if task is not None:
            if task[0]==key and not task[1].done:
                return
            task[1].cancel()
            self.refRunTask=None
        if key is None:
            self.refSigmaQLabelUpdate()
            return
        try:
            exp=self.specExperiment()
        except Exception as err:                 # noqa: BLE001 (no run's median for a file the reader cannot read)
            self.log.info('Qz resolution of the run not worked out: %s',err,exc_info=True)
            return
        qc,kw=key[1],self.refRunReduceArgs()
        t=progressmod.BackgroundTask(lambda progress:qres_run.run_resolution(exp,qc,reduce=kw,progress=progress),
                                     label=self.REF_RUN_LABEL,name=self.REF_RUN_THREAD)
        self.refRunTask=(key,t)
        timer=getattr(self,'refRunTimer',None)
        if timer is None:
            timer=self.refRunTimer=QTimer(self)
            timer.timeout.connect(self.refRunResPoll)
        timer.start(self.REF_RUN_POLL_MS)
        self.refSigmaQLabelUpdate()
        self.statusProgress.refresh()

    def refRunResPoll(self,force=False):
        """The run's thread is done: its median is kept for its key and shown, and Messages says it when it is not
        the line said last; stopped (Cancel) or failed, Messages says so. Not while the window waits for other work
        (waitingForTask), unless ``force`` (refRunResWait)."""
        task=getattr(self,'refRunTask',None)
        if task is None:
            if getattr(self,'refRunTimer',None) is not None:
                self.refRunTimer.stop()
            return
        if getattr(self,'waitingForTask',0) and not force:
            return
        key,t=task
        self.statusProgress.refresh()
        stopped=t.progress.cancelled
        if not (t.done or stopped):
            return
        self.refRunTask=None
        self.refRunTimer.stop()
        if stopped:
            self.notify('Qz resolution of the run: stopped; the edges fitted so far are kept for the next time.',
                        title='Reflectivity',level='info')
        elif t.error is not None:
            self.log.info('Qz resolution of the run failed: %s',t.error)
            self.notify('Qz resolution of the run: not worked out (%s).' % t.error,title='Reflectivity',level='info')
        else:
            self.refRunRes=(key,t.result)
            if key==self.refRunKey():
                line=t.result.summary(self.refRunEnergy())
                if line!=getattr(self,'refRunSaid',None):
                    self.refRunSaid=line
                    self.notify(line+'.',title='Reflectivity',level='info')
                self.refRunWrite()
        self.refSigmaQLabelUpdate()
        self.statusProgress.refresh()

    def refRunSettings(self):
        """The run's median as the workbook keeps it (Settings, section qres_run): the SPEC file's own, not a
        result's, so that a result saved before it was done is not saved again for it. With each edge it was made
        of and the settings its edges were reduced with; None while there is none for the window as it is now."""
        run=self.refRunResNow()
        if run is None:
            return None
        num=lambda x:float(x) if np.isfinite(x) else None
        kw=self.refRunReduceArgs()
        kw['errors']=script_kw(kw['errors'])
        return dict(run.as_dict(),reduce=kw,
                    edges=[dict(scan=e.scan,energy_kev=num(e.energy_kev),sigma_q=num(e.sigma_q),read=bool(e.read),
                                flags=list(e.flags),error=e.error[:160]) for e in run.edges])

    def refRunWrite(self):
        """Keep the run's median in the workbook (refRunSettings) when it changed since it was last written there and
        the workbook exists; else the next save writes it (saveToWorkbook), as it does when another reader holds the
        workbook now."""
        run=self.refRunSettings()
        if run is None or run==getattr(self,'refRunWritten',None):
            return
        try:
            if not os.path.exists(self.workbookPath()):
                return
            wb=self.openWorkbook()
            wb.set_settings('qres_run',run)
            self.saveWorkbook(wb)
            self.refRunWritten=run
        except Exception as e:                   # noqa: BLE001 (read-only, or unreadable: the next save writes it)
            self.workbookCache=None
            self.log.info("the run's median not written to the workbook now: %s",e)

    def refRunResWait(self):
        """Wait for the run's median under way, handling events (Cancel in the status bar stops it); for scripts
        and tests (Save and Export do not wait: they keep the run's median when it is done)."""
        task=getattr(self,'refRunTask',None)
        if task is None:
            return
        self.waitingForTask=getattr(self,'waitingForTask',0)+1
        try:
            while getattr(self,'refRunTask',None) is task and not (task[1].wait(0.02) or task[1].progress.cancelled):
                self.statusProgress.refresh()
                QApplication.processEvents()
        finally:
            self.waitingForTask-=1
        if getattr(self,'refRunTask',None) is task:
            self.refRunResPoll(force=True)

    def refRunDrop(self):
        """The window closes: the run's median under way is stopped and its poll ended, so nothing of it is said or
        written to the workbook after Close (main man, 2026-12-22, on #870); the edges fitted so far stay in qres_run's
        cache, as after a Cancel."""
        task,self.refRunTask=getattr(self,'refRunTask',None),None
        if task is not None:
            task[1].cancel()
        timer=getattr(self,'refRunTimer',None)
        if timer is not None:
            timer.stop()

    def refRfSmear(self):
        """#864: {sigma_q, beta, energy_kev} when 'R_F with resolution' is ticked and σ_Q was fitted for the
        reflectivity on show, else None: R/R_F is then divided by the sharp R_F, as the legacy files are."""
        if not self.prefs.get('rrf_resolution',False):
            return None
        fit=getattr(self,'refEdgeFit',None)
        if not self.refSigmaQUsable(fit):
            return None
        return dict(sigma_q=float(fit.sigma_q),beta=float(fit.beta),energy_kev=float(fit.energy_kev))

    def refRF(self,q):
        """R_F for the R/R_F of the reflectivity on show: the window's sharp ``fresnel``, or R_F smeared by its fitted
        Qz resolution when 'R_F with resolution' is ticked (refRfSmear, #864)."""
        smear=self.refRfSmear()
        if smear:
            from lss_core import fresnel
            return fresnel.rf_of(q,self.refQc,smear)
        return self.fresnel(q,self.refQc)

    def refRrfResolutionToggled(self,on):
        """'R_F with resolution' (#864; off by default): kept as the preference, and R/R_F drawn again."""
        self.setPreference('rrf_resolution',bool(on))
        if on and len(getattr(self,'refData',[])) and not self.refSigmaQUsable(getattr(self,'refEdgeFit',None)):
            self.notify('R_F with resolution: no Qz resolution was fitted for this reflectivity, so R/R_F keeps the '
                        'sharp R_F.',title='Reflectivity',level='info')
        if len(getattr(self,'refData',[])):
            self.updateRefPlotData()

    def refQoffFollowQc(self):
        """#864: a new Qc moves Qoff one for one (docs/studies/qoff/summary.md), so Qoff and σ_Q are fitted again at
        it, by themselves, when Qoff was set by itself; a typed Qoff is kept. True when the field changed."""
        try:
            qc=float(self.ui.refQcLineEdit.text())
        except ValueError:
            return False
        last=getattr(self,'refQoffFitQc',None)
        if last is None or abs(qc-last)<5e-7 or len(getattr(self,'refData',[]))<5:
            return False
        return self.refAutoProposeQoff()

    def refAutoProposeQoff(self,force=False):
        """#429 (owner, 2026-12-03) and #864 (owner, 2026-12-21: "get q offset as best as we can, along with the
        resolution of q, don't scale by any bogus factors, and do these things without user input"): for the
        reflectivity on show, Qoff and the Qz resolution σ_Q are fitted together at the edge
        (fresnel.propose_qoff(method='qres_qoff'), the Qres and Qoff joint fit, on a worker) and σ_Q is shown beside the Qoff box, whatever sets
        Qoff. Qoff is then set by the way chosen in that box (refQoffMode; default the Qres and Qoff joint fit, which falls back
        to the sharp edge fit where it finds no width) and put into the field without a redraw (the caller draws).
        Not in 'Manual', and (unless ``force``) not over a Qoff the user typed since the last automatic one. 'Edge
        fit + SPEC file' is not built yet (lss_core.qoff_informed): the sharp edge fit is used, and the message says
        so. No error is widened by the misfit: χ²/dof is said beside it. Returns True when the field was changed."""
        from lss_core import fresnel, orso
        mode=self.refQoffMode()
        try:
            data=np.asarray(self.refData,dtype=float)
            qc=float(self.ui.refQcLineEdit.text())
        except (TypeError,ValueError):
            return False
        if data.ndim!=2 or len(data)<5 or data.shape[1]<3:
            self.refShowSigmaQ(None)
            return False
        note=''
        method=mode
        if mode=='informed':
            from lss_core import qoff_informed
            note=' (%s; the sharp edge fit is used)' % qoff_informed.NOT_YET
            method='edge'
        energy,beta=self.refEdgeEnergyBeta(qc)
        q,r,e=data[:,0],data[:,1],data[:,2]

        def work(progress):
            joint=fresnel.propose_qoff(q,r,e,qc=qc,method='qres_qoff',bootstrap=orso.SQZ_BOOTSTRAP,beta=beta,
                                       energy_kev=energy)
            if method in ('qres_qoff','manual'):
                return joint,joint
            other=fresnel.propose_qoff(q,r,e,qc=qc,method=method,bootstrap=50 if method=='edge' else 0)
            return joint,other
        try:
            got=self.runInBackground('Set Qoff',work)
        except Exception as err:
            self.log.info('Qoff not set by itself: %s',err,exc_info=True)
            return False
        if got is statusprogress.BUSY:
            return False
        joint,prop=got
        self.refQoffFitQc=qc
        self.refShowSigmaQ(joint.edge_fit)
        self.refRunResStart()                    # #864, 2026-12-22: the run's median, on a thread
        if mode=='manual':
            return False
        try:
            shown=float(self.ui.refQoffLineEdit.text())
        except ValueError:
            shown=None
        auto=getattr(self,'refQoffAuto',None)
        if not force and shown is not None and shown!=0.0 and (auto is None or abs(shown-auto)>5e-7):
            return False                         # typed by the user: kept (σ_Q is shown all the same)
        if not getattr(prop,'ok',False):
            if getattr(prop,'note',''):
                self.notify('Qoff not set: %s' % prop.note,title='Reflectivity',level='info')
            return False
        self.refQoffProposal=prop
        shown='%.5f' % (round(prop.qoff,5)+0.0)          # never '-0.00000'
        self.refQoffAuto=float(shown)
        self.ui.refQoffLineEdit.setText(shown)
        self.notify(self.refQoffMessage(prop,joint.edge_fit,note),title='Reflectivity',level='info')
        return True

    def refQoffMessage(self,prop,fit,note=''):
        """The line Messages gets when Qoff is set by itself: the value and its counting error (never widened by the
        misfit: χ²/dof beside it), the way, and σ_Q where the joint fit read it, or why not."""
        err=(' +/- %.1e' % prop.sigma) if prop.sigma==prop.sigma and prop.sigma else ''
        chi=(', chi2/dof %.1f' % prop.chi2_dof) if prop.chi2_dof is not None and np.isfinite(prop.chi2_dof) else ''
        what=self.REF_QOFF_WHAT.get(prop.method,prop.method)
        if prop.method=='qres_qoff':
            res=('; with it the Qz resolution sigma_Q %.2e +/- %.1e 1/A (FWHM %.2e, %.0f urad)'
                 % (fit.sigma_q,fit.sigma_q_err,fit.fwhm,fit.sigma_alpha_urad))
        elif self.refSigmaQUsable(fit):
            res=('; the Qres and Qoff joint fit gives sigma_Q %.2e +/- %.1e 1/A (FWHM %.2e) and Qoff %+.5f'
                 % (fit.sigma_q,fit.sigma_q_err,fit.fwhm,fit.qoff))
        elif fit is not None and fit.ok:
            from lss_core import fresnel
            res=('; the Qres and Qoff joint fit found no width it could separate from the offset (%s), so no '
                 'sigma_Q is given' % ', '.join(f for f in fit.flags if f in fresnel.QRES_QOFF_REFUSED_BY))
        else:
            res='; no sigma_Q: %s' % (getattr(fit,'note','') or 'the Qres and Qoff joint fit was not made')
        return ('Qoff %+.5f%s 1/A from the %s%s%s, set by itself%s. The box beside Qoff chooses another way, or Manual.'
                % (prop.qoff,err,what,chi,note,res))

    def setRefQoff(self,qoff):
        self.ui.refQoffLineEdit.setText('%.5f' % qoff)
        self.updateRefPlotData()

    # ---- F92 (owner, 2026-11-23; main man's core, lss_core.masks): drops kept as a mask ----

    def refMask(self):
        """The workbook's reflectivity mask (lss_core.masks), or an empty one
        when no SPEC file is open or the workbook cannot be read."""
        from lss_core import masks
        if not getattr(self,'specFileName',None):
            return masks.Mask()
        try:
            return masks.load(self.openWorkbook())
        except Exception as e:
            self.log.info('mask not read: %s',e,exc_info=True)
            return masks.Mask()

    def refDoubtFor(self):
        """#621: the monitor rule (#601, the preference's settings) on the frames just read, before repeats are
        merged, judged as Experiment.reflectivity(monitor_doubt=) judges them (its _reflectivity_doubt: each scan's
        Monc against Monp, its background boxes over Monc the witness, below 1.5 Qc judged by the step test only);
        refApplyMask leaves its points out with the masked ones, as the core does. The legacy patch never takes
        the rule. Sets refDoubtUsed (the settings the recipe writes; None: not applied) and refDoubtLeftOut."""
        self.refDoubtUsed,self.refDoubtLeftOut,self.refDoubtGone=None,[],[]
        self.refDoubtInput,self.refDoubtJudged,self.refDoubtStale=None,{},False
        if getattr(self,'refMethodUsed','joint')=='legacy':
            return
        s=self.monitorDoubt()
        rows={int(k):np.array(np.atleast_2d(v),float) for k,v in self.scanqzframe.items()}   # copies: the joins scale
        pts={int(k):[int(p_) for p_ in v] for k,v in self.refRowPoints.items()}                # the scans in place (T3)
        try:
            qc=float(self.ui.refQcLineEdit.text())
            rep=self.specExperiment()._reflectivity_doubt(rows,pts,s,qc)
        except Exception as e:      # noqa: BLE001 (the patch goes on without the rule, and its recipe says so)
            self.log.info('monitor rule not applied to the Ref Patch',exc_info=True)
            self.notify('Ref Patch: the monitor rule was not applied (%s).' % e,title='Ref Patch')
            return
        self.refDoubtUsed=s
        self.refDoubtLeftOut=[(int(a),int(b)) for a,b in rep.left_out()]
        self.refDoubtInput=(rows,pts)               # judged again if Qc changes after the patch (refDoubtQcCheck)
        self.refDoubtJudged={qc:sorted(self.refDoubtLeftOut)}
        self.monitorDoubtNotes('Ref Patch',rep)

    def refDoubtQcCheck(self):
        """#621: the rule judges the points below 1.5 Qc by its step test only, and the recipe writes the Qc in the
        field when it is written; so a Qc changed after the patch (the Subphase menu, Enter in the field) is judged
        again on the frames the patch read. Where the rule then leaves out other points, the reflectivity on show
        is no longer what its recipe remakes: said once in Messages, not saved automatically, and its recipe a
        note, until Ref Patch is pressed again or Qc set back (refDoubtStale)."""
        if getattr(self,'refDoubtUsed',None) is None or getattr(self,'refDoubtInput',None) is None:
            return
        try:
            qc=float(self.ui.refQcLineEdit.text())
        except ValueError:
            return
        judged=self.refDoubtJudged
        if qc not in judged:
            try:
                rep=self.specExperiment()._reflectivity_doubt(*self.refDoubtInput,self.refDoubtUsed,qc)
                judged[qc]=sorted((int(a),int(b)) for a,b in rep.left_out())
            except Exception:       # noqa: BLE001 (not judged: taken as changed, the safe side)
                self.log.info('monitor rule not judged again at Qc %g',qc,exc_info=True)
                judged[qc]=None
        stale=judged[qc]!=sorted(self.refDoubtLeftOut)
        if stale and not self.refDoubtStale:
            self.notify('Ref Patch: at Qc %.5f the monitor rule leaves out other points than the patch did (%d then, '
                        '%s now); press Ref Patch again. The reflectivity on show is not saved until then.'
                        % (qc,len(self.refDoubtLeftOut),'?' if judged[qc] is None else len(judged[qc])),
                        title='Ref Patch')
        self.refDoubtStale=stale

    def refApplyMask(self):
        """Leave the masked points out of the scans about to be patched, after
        repeats are merged, as exp.reflectivity(mask=) does: a point of a repeat
        merged away masks the same position of the scan it went into. A scan
        whose every selected point is masked is kept whole, with a message
        (left out, Restore all would be out of reach). The points the monitor
        rule leaves out (refDoubtFor, #621) go the same way, kept apart from the
        mask in refDoubtGone (the recipe's monitor_doubt= leaves them out again)."""
        self.refMaskUsed,self.refMaskedRows,self.refDoubtGone=[],{},[]
        mask=self.refMask()
        full=[(s_,p_) for s_,p_,_,_ in getattr(self,'refSaturated',[])]
        if full and not self.prefs.get('ref_keep_saturated',False):    # lower bounds: left out (#388)
            mask=type(mask)(list(mask.pairs())+full)
        doubt=[tuple(sp) for sp in getattr(self,'refDoubtLeftOut',None) or []]
        if not mask.pairs() and not doubt:
            return
        alias={}
        for group in getattr(self,'refMerged',[]):
            for m in group[1:]:
                alias[int(m)]=group[0]
        pts={int(k):v for k,v in getattr(self,'refRowPoints',{}).items()}

        def wanted(pairs):
            want={}
            for s_,p_ in pairs:
                tgt=s_
                while tgt in alias:
                    tgt=int(alias[tgt])
                if tgt!=s_:
                    if s_ not in pts or p_ not in pts[s_] or tgt not in pts:
                        continue
                    p_=pts[tgt][pts[s_].index(p_)]
                want.setdefault(tgt,set()).add(p_)
            return want
        want,rule=wanted(mask.pairs()),wanted(doubt)
        for k in list(self.scanqzframe):
            n=int(k)
            mine,ruled=want.get(n,set()),rule.get(n,set())
            if not (mine or ruled) or n not in pts:
                continue
            rows=np.atleast_2d(self.scanqzframe[k])
            if len(pts[n])!=len(rows):
                continue
            keep=[i for i,p_ in enumerate(pts[n]) if p_ not in mine and p_ not in ruled]
            gone=[i for i,p_ in enumerate(pts[n]) if p_ in mine or p_ in ruled]
            if not gone:
                continue
            if not keep:
                self.notify('Every selected point of scan %d is masked; the scan is used whole. Restore all in the '
                            'patch window clears its mask.' % n,title='Ref Patch')
                continue
            masked=[i for i in gone if pts[n][i] in mine]     # drawn as masked; the rule's points are not (#621)
            if masked:
                self.refMaskedRows[n]=rows[masked].copy()
            self.refMaskUsed+=[(n,pts[n][i]) for i in gone if pts[n][i] in mine]
            self.refDoubtGone+=[(n,pts[n][i]) for i in gone if pts[n][i] not in mine]
            self.scanqzframe[k]=rows[keep]
            self.refRowPoints[k]=[pts[n][i] for i in keep]
            if k in getattr(self,'scanqzmon',{}) and len(self.scanqzmon[k])==len(rows):
                self.scanqzmon[k]=[self.scanqzmon[k][i] for i in keep]
        self.refMaskUsed.sort()
        if full:
            kept=self.prefs.get('ref_keep_saturated',False)
            self.notify('Ref Patch: %d point%s with saturated pixels in the box (lower bounds): %s; %s.'
                        % (len(full),'s' if len(full)!=1 else '',', '.join('S%d pt %d' % sp for sp in full),
                           'kept (Preferences)' if kept else 'left out; Restore all in the patch window brings them back'),
                        title='Ref Patch',level='info')
        stored=[sp for sp in self.refMaskUsed if tuple(sp) not in set(full)]     # the workbook's, not the saturated
        if stored:
            self.notify('Ref Patch: %d masked point%s left out from the start (%s; kept in the workbook). Restore all '
                        'in the patch window brings them back.' % (len(stored),'s' if len(stored)!=1
                        else '',', '.join('S%d pt %d' % sp for sp in stored)),title='Ref Patch',level='info')

    def refRecordMask(self):
        """Keep the finished patch's drops as the mask, over raw points
        (lss_core.reflectivity.drop_points): the next Ref Patch of these scans
        leaves them out from the start (owner F92: "saved as a mask in the
        config file")."""
        from lss_core import masks
        if not getattr(self,'refDrops',None) or not getattr(self,'specFileName',None):
            return
        try:
            order=list(self.refPatchOrder)
            pts={k:self.refPatchPoints[k] for k in order}
            removed,_=reflectivity.drop_points({k:self.refPatchInput[k] for k in order},order,pts,self.refDrops)
        except (KeyError,IndexError,ValueError) as e:
            self.log.info('drops not kept as the mask: %s',e,exc_info=True)
            self.notify('The drops of this patch could not be kept as the mask (%s); the curve is as shown.' % e,
                        title='Ref Patch')
            return
        removed=[(int(a),int(b)) for a,b in removed]
        try:
            wb=self.openWorkbook()
            mask=masks.load(wb)
            mask.add(removed)
            masks.save(wb,mask)
            self.saveWorkbook(wb)
        except workbookmod.WorkbookReadOnly:
            self.workbookCache=None
            self.notify('The drops are not kept as the mask: %s (the yellow light). The curve is as shown.'
                        % self.readerLockText(),title='Ref Patch')
            return
        except Exception as e:
            self.workbookCache=None
            self.notify('The drops could not be kept as the mask in %s: %s' % (self.workbookPath(),e),title='Ref Patch')
            return
        self.notify('Dropped points kept as the mask in %s (%s): the next Ref Patch of these scans leaves them out '
                    'from the start; Restore all in the patch window brings them back.'
                    % (os.path.basename(self.workbookPath()),', '.join('S%d pt %d' % sp for sp in removed)),
                    title='Ref Patch',level='info')

    def refRestoreAll(self):
        """The patch window's Restore all: the mask of these scans emptied and
        the drops of this patch undone; the patch starts again (owner F92)."""
        from lss_core import masks
        if self.refPatchClosed():
            return
        scans={int(k) for k in getattr(self,'refRowPoints',{})}
        mask=self.refMask()
        mine=[tuple(sp) for sp in mask.pairs() if sp[0] in scans]
        nd=sum(len(d) for v in getattr(self,'refDrops',{}).values() for d in v)
        if not mine and not nd:
            self.notify('Nothing to restore: no point of scans %s is masked and none was dropped in this patch.'
                        % listText(sorted(scans)),title='Ref Patch',level='info')
            return
        if mine:
            try:
                wb=self.openWorkbook()
                mask=masks.load(wb)
                mask.remove(mine)
                masks.save(wb,mask)
                self.saveWorkbook(wb)
            except workbookmod.WorkbookReadOnly:
                self.workbookCache=None
                self.notify('The mask is not cleared: %s (the yellow light).' % self.readerLockText(),
                            title='Ref Patch')
                return
            except Exception as e:
                self.workbookCache=None
                self.notify('The mask could not be cleared in %s: %s' % (self.workbookPath(),e),title='Ref Patch')
                return
        self.notify('Restored %d masked point%s of scans %s%s; the patch starts again from the first join.'
                    % (len(mine),'s' if len(mine)!=1 else '',listText(sorted(scans)),
                       ' and the %d dropped in this patch' % nd if nd else ''),title='Ref Patch',level='info')
        self.refPatchEnded=True
        self.uirefpatch.close()
        self.refRestorePrevious()
        self.pilRefPatchData()

    def refMaskedArray(self,scale):
        """The masked rows (Qz, R, dR) of the scans with a scale in ``scale``
        ({scan: factor}), each scaled like its scan; empty (0, 3) if none."""
        out=[]
        for n,rows in getattr(self,'refMaskedRows',{}).items():
            f=None
            for k,v in scale.items():
                if int(k)==n:
                    f=v
            if f is None:
                continue
            r=np.array(np.atleast_2d(rows)[:,:3],dtype=float)
            r[:,1:3]*=f
            out.append(r)
        return np.vstack(out) if out else np.zeros((0,3))

    def refDrawMasked(self,ax,fac):
        """Masked points in the patch window: grey crosses, scaled like their
        scans (the next scan by the factor on show)."""
        scale=dict(getattr(self,'refScale',{}))
        if self.pilreforder+1<len(self.pilrefsort):
            scale[self.pilrefsort[self.pilreforder+1]]=fac
        m=self.refMaskedArray(scale)
        if len(m):
            ax.plot(m[:,0],m[:,1],'x',color='0.45',ms=8,mew=1.5,label='masked (%d)' % len(m),gid='masked')

    def refDrawJoinFit(self,ax):
        """F74 in the Ref Patch window: with View > Residuals above fits on
        and the joint fit, the fitted curve over the join's window (dashed,
        on the old scan's scale, χ²/dof in its label) and the residuals of
        both scans' fitted points in the panel above, weighted by the fit's
        own variance (lss_core.reflectivity.join_fit_residuals). Nothing,
        and no panel, otherwise. Returns the fit drawn or None."""
        fit=None
        if self.fitResidualsShown() and self.refActiveMethod()=='joint' and self.pilreforder+1<len(self.pilrefsort):
            j=self.pilreforder
            old=self.scanqzframe[self.pilrefsort[j]] if j==0 else self.pilrefdata
            fit=reflectivity.join_fit_residuals(old,self.scanqzframe[self.pilrefsort[j+1]])
        rax=residuals.panel(ax,fit is not None)
        if fit is None:
            return None
        red=fit['chi2']/fit['dof'] if fit['dof']>0 else None
        ax.plot(fit['q'],fit['mu_a'],'--',color='k',lw=V.FIT_LW,gid='joint fit',
                label=residuals.chi2_label('joint fit (order %d)' % fit['order'],red))
        p=getattr(self,'pilreforder',0)
        for key,colour in (('a',V.colour(p)),('b',V.colour(p+1))):   # the two scans' colours (views.plot)
            q,r=fit[key]
            residuals.draw(rax,q,r,np.zeros(len(r)),np.ones(len(r)),color=colour)
        return fit

    def refRedrawPreview(self):
        """Redraw the Ref Patch window's join on show, when one is open (a
        finished or closed patch is left alone)."""
        w=getattr(self,'uirefpatch',None)
        if (w is None or not w.isVisible() or not getattr(self,'pilrefsort',None)
                or getattr(self,'pilreforder',0)+1>=len(self.pilrefsort)):
            return
        self.pilRefPatchPlot()

    def drawRefMasked(self,ax,norm):
        """Masked points on the Reflectivity tab: grey crosses at their Qz and R,
        scaled like their scans and normalised, offset and divided by R_F as the
        curve is; not in the files (they were left out of the reduction)."""
        if getattr(self,'refpatchindex',0)!=1 or not getattr(self,'refMaskedRows',None):
            return
        m=self.refMaskedArray(getattr(self,'refScale',{}) or {})
        if not len(m) or not norm:
            return
        m[:,1:3]/=norm
        if self.ui.refRRFCheckBox.checkState()!=0:
            m[:,0]=m[:,0]+self.refQoff
            m[:,1]=m[:,1]/self.refRF(m[:,0])
        if self.ui.refQzSqrCheckBox.checkState()!=0:
            m[:,0]=m[:,0]**2
        ax.plot(m[:,0],m[:,1],'x',color='0.45',ms=8,mew=1.5,label='masked (%d)' % len(m),gid='masked')

    def setupRefCovarianceBox(self):
        """The Ref Patch export's "+ covariance" option, just after its Save button."""
        from PyQt5.QtWidgets import QCheckBox
        box=QCheckBox('+ covariance',self)
        box.setObjectName('refCovarianceCheckBox')
        box.setChecked(True)        # owner, 2026-12-01 (#142 B2, #340): on by default
        addendumtip.tip(box,'Export also writes the covariance sidecars of the points, for fits that can use them.',
                        'ref.covariance')
        exp=self.ui.refExportPushButton
        save=self.saveButtons.get('ref')
        anchor=save if save is not None else exp

        def find(layout):
            for k in range(layout.count()):
                it=layout.itemAt(k)
                if it.widget() is anchor:
                    return layout,k
                if it.layout() is not None:
                    r=find(it.layout())
                    if r:
                        return r
            return None
        top=anchor.parentWidget().layout() if anchor.parentWidget() is not None else None
        found=find(top) if top is not None else None
        if found:
            found[0].insertWidget(found[1]+1,box)
        self.refCovarianceCheckBox=box
        orso=QCheckBox('+ ORSO',self)       # F25, #148 (owner, 2026-11-27: a checkbox, on by default)
        orso.setObjectName('refOrsoCheckBox')
        orso.setChecked(bool(self.prefs.get('export_orso',True)))
        addendumtip.tip(orso,'Export also writes <name>.ort, the ORSO reflectivity file.','ref.orso')
        orso.toggled.connect(lambda on:self.setPreference('export_orso',bool(on)))
        if found:
            found[0].insertWidget(found[1]+2,orso)
        self.refOrsoCheckBox=orso
        legacy=QCheckBox('+ legacy',self)   # #372 (owner, 2026-12-07: a tick box, off by default)
        legacy.setObjectName('refLegacyCheckBox')
        legacy.setChecked(bool(self.prefs.get('export_legacy',False)))
        addendumtip.tip(legacy,'Export also writes the same scans patched by the legacy method, as _ref_legacy.txt and _rrf_legacy.txt.',
                        'ref.legacy')
        legacy.toggled.connect(lambda on:self.setPreference('export_legacy',bool(on)))
        if found:
            found[0].insertWidget(found[1]+3,legacy)
        self.refLegacyCheckBox=legacy

    def refCorrections(self):
        """The reduction of the reflectivity on show, in words, for the ORSO header (F25, #148)."""
        out=[]
        u=self.ui
        mode=self.monitorMode()
        out.append('frames normalised by the monitor (%s)' % {'photons':'per incident photon','gain':'Monc current, '
                   'with its gain'}.get(mode,'Monc counts'))
        out.append('absorbers: %s' % self.absorberText())
        out.append('ROI %s pixels, background from the side boxes at offset %s' % (u.refSlitLineEdit.text().strip(),
                                                                                  u.refBGOffLineEdit.text().strip()))
        try:
            out.append('error model: %s' % self.errorModel.describe())
        except Exception:
            pass
        if getattr(self,'refpatchindex',0)==1:
            out.append('scans joined by Ref Patch (%s%s)' % (getattr(self,'refMethodUsed','') or 'joint fit',
                       {'stitched':'; stitched: factors fitted, then points merged',
                        'points':'; every point as measured'}.get(getattr(self,'refOutputUsed',None),'')))
        if u.refNormFacCheckBox.checkState()!=0:
            out.append('divided by the normalisation factor %s' % u.refNormLineEdit.text().strip())
        else:
            out.append('normalised to the plateau below Qc %s' % u.refQcLineEdit.text().strip())
        if getattr(self,'refMaskUsed',None):
            out.append('points dropped (the workbook mask): %s' % self.refMaskUsed)
        return out

    def refEdgeSubphase(self,wavelength):
        """(Qc, beta) for the edge fit behind the .ort's sQz (#168): Qc from the
        Reflectivity tab; beta of the subphase whose Qc that is (the Qc menu's
        list), else water's at the energy of ``wavelength``."""
        from lss_core import absorbers, fresnel
        try:
            qc=float(self.ui.refQcLineEdit.text())
        except ValueError:
            qc=fresnel.QC_WATER
        energy=absorbers.energy_kev(wavelength)
        sub=next((s for s in fresnel.SUBPHASES if abs(s.qc-qc)<5e-6),fresnel.subphase('water'))
        try:
            return qc,fresnel.subphase_beta(sub,energy)
        except ValueError:          # an energy outside the absorption table: water's default inside the fit
            return qc,None

    def saveRefCovariance(self,name):
        """Write <name>_ref.cov.json (and _rrf.cov.json) for the files just
        saved (lss_core.covariance_export): the patch is replayed from the
        unscaled scans with the method it was made with (refMethodUsed), the
        same drops and known factors, and nothing
        is written unless the replay equals the saved arrays (hand-off T10)."""
        from lss_core import covariance_export as ce
        title='Covariance'
        try:
            ref,rrfcd=self.refCovData()
            written=[]
            if np.array_equal(ref.array(),np.asarray(self.normRefData,dtype=float)[:,:3]):
                written.append(ce.write_sidecar(name+'_ref.cov.json',ref,name+'_ref.txt'))
            else:
                self.notify('No covariance written for %s_ref.txt: it does not match the reduction.' % name,title=title)
            if rrfcd is not None and getattr(self,'RrfData',None) is not None:
                if np.array_equal(rrfcd.array(),np.asarray(self.RrfData,dtype=float)[:,:3]):
                    written.append(ce.write_sidecar(name+'_rrf.cov.json',rrfcd,name+'_rrf.txt'))
                else:
                    self.notify('No covariance written for %s_rrf.txt: it does not match the reduction.' % name,title=title)
        except Exception as e:
            self.notify('No covariance written: %s' % e,title=title)
            return
        if written:
            self.notify('Covariance written: '+', '.join(os.path.basename(p) for p in written),title=title,level='info')

    def refLegacyArrays(self):
        """#372: (ref, rrf) arrays of the legacy patch of the Ref Patch on show (docs/handoff/19 section 2.5): the
        unscaled scans, drops and known ratios it was made from, patched by the legacy method
        (covariance_export.tracked_chain 'legacy', its folded error column), then the window's Qc, Qoff and
        normalisation (covariance_export.finish), as Experiment.save(covariance='contract') writes them. A patch of
        one scan has no join: its arrays are those on show. Raises ValueError when there is no Ref Patch on show."""
        from lss_core import covariance_export as ce
        if getattr(self,'refpatchindex',0)!=1:
            raise ValueError('they exist only for a Ref Patch')
        inp=getattr(self,'refPatchInput',None)
        order=list(getattr(self,'refPatchOrder',[]) or [])
        if inp is None or len(order)<2:
            rrf=getattr(self,'RrfData',None)
            return (np.asarray(self.normRefData,dtype=float)[:,:3],
                    None if rrf is None else np.asarray(rrf,dtype=float)[:,:3])
        nf=float(self.ui.refNormLineEdit.text()) if self.ui.refNormFacCheckBox.checkState()>0 else None
        chain=ce.tracked_chain(inp,order,self.refDrops,getattr(self,'refFactors',None),'legacy',None)
        ref,rrf=ce.finish(chain.covdata('legacy'),self.refQc,self.refQoff,nf,True,rf_smear=self.refRfSmear())
        return ref.array(),(None if rrf is None else rrf.array())

    def saveRefLegacy(self,name):
        """#372: <name>_ref_legacy.txt and <name>_rrf_legacy.txt beside the files just exported (refLegacyArrays),
        in the files' own format; a message says which, or why none."""
        from lss_core import covariance_export as ce
        title='Legacy files'
        try:
            ref,rrf=self.refLegacyArrays()
        except Exception as e:
            self.notify('No legacy files written: %s' % e,title=title)
            return
        written=[name+'_ref_legacy.txt']
        np.savetxt(written[0],ref,fmt=ce.TEXT_FMT)
        if rrf is not None:
            written.append(name+'_rrf_legacy.txt')
            np.savetxt(written[1],rrf,fmt=ce.TEXT_FMT)
        self.notify('Legacy files written: '+', '.join(os.path.basename(p) for p in written),title=title,level='info')

    def refCovData(self):
        """(ref, rrf) CovData of the reflectivity on show (lss_core.covariance_export): the stitched output's
        own (refOutputCD, #379), or the averaged chain replayed from the
        unscaled scans with the method it was made with (refMethodUsed), the same drops, known factors and foil
        prior; then the window's normalisation. Raises ValueError when there is none (not a Ref Patch of two or
        more scans) or the replay is not the patch on show (hand-off T10). Kept until the patch on show changes:
        the workbook stores it with the result (#395) and the Export writes it."""
        from lss_core import covariance_export as ce
        inp=getattr(self,'refPatchInput',None)
        if self.refpatchindex!=1 or inp is None or len(getattr(self,'refPatchOrder',[]))<2:
            raise ValueError('it exists only for a Ref Patch of two or more scans')
        nf=float(self.ui.refNormLineEdit.text()) if self.ui.refNormFacCheckBox.checkState()>0 else None
        shown=np.asarray(self.refData,dtype=float)
        key=(shown.tobytes(),shown.shape,float(self.refQc),float(self.refQoff),nf,id(inp),
             id(getattr(self,'refOutputCD',None)))
        cached=getattr(self,'refCovCache',None)
        if cached is not None and cached[0]==key:
            return cached[1]
        method=getattr(self,'refMethodUsed',None) or reflectivity.DEFAULT_PATCH_METHOD
        foil_set=None     # known foil ratios that change the same foil are correlated in the covariance (#373)
        wl=self.specPar.get(self.refPatchOrder[0],{}).get('Wavelength')
        priors=getattr(self,'refPriors',None) or None
        if (getattr(self,'refFactors',None) or priors) and self.prefs['calibrated_foils'] and isinstance(wl,(int,float)) and wl>0:
            foils=absorbers.calibrated(absorbers.energy_kev(wl))
            if foils is not None:
                foil_set=(foils,{k:self.specPar.get(k,{}).get('Absorber') for k in self.refPatchOrder})
        steps=dict(getattr(self,'refStepTerms',None) or {}) if method!='legacy' else {}
        pre=self.refOutputShown()     # #379: the stitched output carries its own covariance
        if pre is None:
            chain=ce.tracked_chain(inp,self.refPatchOrder,self.refDrops,getattr(self,'refFactors',None),method,
                                   steps or None,absorbers=foil_set,prior=priors if method!='legacy' else None)
            if shown.ndim!=2 or shown[:,:3].shape!=chain.data.shape or not np.array_equal(shown[:,:3],chain.data):
                raise ValueError('the patch on show is not the one the last Ref Patch made')
            pre=chain.covdata('legacy')
        rrf=True      # _rrf.txt is always written (owner, 2026-11-26), so is its sidecar
        ref,rrfcd=ce.finish(pre,self.refQc,self.refQoff,nf,rrf,rf_smear=self.refRfSmear())
        ref,rrfcd=self.refBetweenScans(ref,rrfcd,inp,steps if getattr(self,'refBetweenScansUsed',False) else None)
        ref,rrfcd=self.refRateCorrection(ref,rrfcd,inp,pre)
        out=ce.with_parameters(ref,rrfcd,self.refFitParameters(ref))
        self.refCovCache=(key,out)
        return out

    def refRateCorrection(self,ref,rrf,inp,pre):
        """#388: the PILATUS3 rate correction's own error as the sidecar's optional term 'rate_correction'
        (covariance_export.with_rate_correction): each point's from its frame (refRateRel, by the rows' points),
        never in the error column. Nothing without camserver's errors; never stops a covariance."""
        rates=getattr(self,'refRateRel',None) or {}
        if not rates:
            return ref,rrf
        from lss_core import covariance_export as ce
        try:
            pts=getattr(self,'refPatchPoints',None) or {}
            rel={k:np.array([rates.get((int(k),int(p)),np.nan) for p in pts.get(k,[])]) for k in self.refPatchOrder}
            return ce.with_rate_correction(ref,rrf,pre,ce.rate_weights(pre,inp,rel))
        except Exception as e:
            self.log.info('the rate-correction term of the sidecar was not made: %s',e,exc_info=True)
            return ref,rrf

    def refBetweenScans(self,ref,rrf,inp,applied=None):
        """#375: the between-scan step error as the sidecar's optional term (covariance_export.with_between_scans):
        ``applied`` {join: X} the patch used (the Between-scan error preference: taken out of stitch), else (None)
        offered from BETWEEN_SCANS_SPLIT, with the minutes between the scans from each row's point (refPatchPoints)
        and the points' times (scanTimes), as the script's. Never stops a covariance."""
        from lss_core import covariance_export as ce, patching
        order=list(self.refPatchOrder)
        try:
            pts=getattr(self,'refPatchPoints',None) or {}
            minutes=patching.join_minutes(inp,order,pts,lambda k:self.scanTimes(k).start)
            q_los={j:float(np.min(np.atleast_2d(np.asarray(inp[order[j+1]],float))[:,0])) for j in range(len(order)-1)}
            moved={j:self.refJoinMoved(order[j],order[j+1]) for j in range(len(order)-1)}
            from lss_core import joinchecks as jc
            slope=jc.join_slopes(inp,order)
            if applied is not None:
                return ce.with_between_scans(ref,rrf,applied,True,minutes,q_los,moved=moved,slope=slope)
            return ce.with_between_scans(ref,rrf,ce.between_scan_steps(inp,order,minutes,moved=moved,slope=slope),
                                         False,minutes,q_los,moved=moved,slope=slope)
        except Exception as e:
            self.log.info('the between-scan term of the sidecar was not made: %s',e,exc_info=True)
            return ref,rrf

    def refFitParameters(self,ref):
        """#378: the sidecar's optional keys for a fitter's priors (covariance_export.fit_parameters): the
        normalisation; Qoff with its method and error (the way that set it by itself when the field holds its value,
        #864: its error the larger of the fit's counting error and the 7.8e-5 spread between series,
        docs/studies/qoff_resolution_real; 'user' otherwise, no error); and the edge's sQz, as the .ort's (the
        subphase of the Qc field)."""
        from lss_core import absorbers, covariance_export as ce
        q=float(self.refQoff)
        method,err=None,None
        prop=getattr(self,'refQoffProposal',None)
        if getattr(prop,'ok',False) and abs(prop.qoff-q)<5e-6:
            method={'qres_qoff':'Qres and Qoff joint fit','edge':'edge fit','smooth':'roughness'}.get(prop.method,
                                                                                                  prop.method)
            sig=float(prop.sigma) if prop.sigma is not None and np.isfinite(prop.sigma) else 0.0
            err=max(sig,ce.QOFF_SPREAD_BETWEEN_SERIES)
        energy=None
        try:
            wl=self.specPar.get(self.refPatchOrder[0],{}).get('Wavelength')
            energy=absorbers.energy_kev(wl) if isinstance(wl,(int,float)) and wl>0 else None
        except Exception:
            pass
        try:
            # #430: the edge's sQz is a bootstrap fit (0.6 s on NX school); the same curve, Qc, Qoff and energy
            # give the same keys, so they are made once (the payload is asked for by the save and the Export)
            import hashlib,json
            h=hashlib.sha1()
            for a in (ref.x,ref.y,ref.error_column()):
                h.update(np.ascontiguousarray(np.asarray(a,float)).tobytes())
            h.update(json.dumps(ref.provenance or {},sort_keys=True,default=str).encode())
            key=(h.hexdigest(),q,err,method,energy,float(self.refQc))
            cached=getattr(self,'refFitParametersCache',None)
            if cached is not None and cached[0]==key:
                return dict(cached[1])
            edge=getattr(self,'refEdgeFit',None)          # #864: the fit made when Qoff was set, of this curve
            if (edge is None or getattr(self,'refEdgeFitFor',None)!=self.refEdgeFitKey()
                    or abs(float(edge.qc)-float(self.refQc))>5e-7 or energy is None
                    or abs(float(edge.energy_kev)-float(energy))>1e-6):
                edge=None
            out=ce.fit_parameters(ref,qoff=q,qoff_err=err,qoff_method=method,energy_kev=energy,qc=self.refQc,
                                  edge=edge)
            self.refFitParametersCache=(key,dict(out))
            return out
        except Exception as e:                   # the priors never stop a covariance
            self.log.info('the fit parameters of the sidecar were not made: %s',e,exc_info=True)
            return ce.fit_parameters(ref,sqz=False)

    def refCovariancePayload(self):
        """#395 (owner, 2026-12-02: the workbook stores everything for a reflectivity): the covariance of the R on
        show as Workbook.add_result(covariance=) takes it (sigma_meas, W, Sigma, labels, provenance), or None
        (not a Ref Patch, or the replay failed: logged; a save never fails on it)."""
        try:
            ref,_=self.refCovData()
        except Exception as e:
            self.log.info('the covariance was not saved with the reflectivity: %s',e)
            return None
        if not np.array_equal(ref.array(),np.asarray(self.normRefData,dtype=float)[:,:3]):
            self.log.info('the covariance was not saved with the reflectivity: it does not match the reduction')
            return None
        return dict(sigma_meas=ref.sigma_meas,W=ref.W,Sigma=ref.Sigma,labels=list(ref.labels),
                    provenance={k:v for k,v in ref.provenance.items() if k!='kind'},parameters=ref.parameters,
                    optional_terms=ref.optional_terms)
    
    def reflectivityScript(self,name):
        """The lss_core call that reproduces the last patched reflectivity."""
        if self.refpatchindex==0 or not hasattr(self,'refScanList'):
            return '# this reflectivity was made with "Analyze"; that path is not scriptable yet'
        if getattr(self,'refDoubtStale',False):          # #621: refDoubtQcCheck
            return ('# the monitor rule leaves out other points at the Qc in the field than this patch did; press '
                    'Ref Patch again for a script')
        scans=[n for n in self.refScanList if n not in self.refDroppedScans]
        kw=['slit=(%s)' % self.ui.refSlitLineEdit.text().strip(),
            'bg_offset=%r' % float(self.ui.refBGOffLineEdit.text()),
            'direction=%r' % str(self.ui.refBGDirComboBox.currentText()),
            'qc=%r' % float(self.ui.refQcLineEdit.text())]
        if float(self.ui.refQoffLineEdit.text())!=0:
            kw.append('qoff=%r' % float(self.ui.refQoffLineEdit.text()))
        smear=self.refRfSmear()
        if smear:                                # #864: R/R_F divided by R_F smeared by the fitted resolution
            kw.append('rf_smear=%r' % smear)
        if self.ui.refNormFacCheckBox.checkState()!=0:
            kw.append('norm_factor=%r' % float(self.ui.refNormLineEdit.text()))
        if getattr(self,'refMaskUsed',None):
            kw.append('mask=%r' % [list(sp) for sp in self.refMaskUsed])
        if self.refDrops:
            kw.append('drops=%r' % {k:v for k,v in sorted(self.refDrops.items())})
        if getattr(self,'refFactors',None):
            kw.append('factors=%r' % {k:(float(v[0]),float(v[1])) for k,v in sorted(self.refFactors.items())})
        if getattr(self,'refMethodUsed','joint')!='legacy' and not getattr(self,'refFoilPriorUsed',True):
            kw.append('foil_prior=False')
        if getattr(self,'refMethodUsed','joint')!='legacy':   # #520: always said, so a recipe remakes as it was
            kw.append('between_scans=%r' % bool(getattr(self,'refBetweenScansUsed',False)))
        if self.refMerged:
            kw.append('merge=%r' % self.refMerged)
            if getattr(self,'refRepeatsUsed','monitors')!='monitors':
                kw.append('repeats=%r' % self.refRepeatsUsed)
        if self.ui.pilLowQzCorCheckBox.checkState()!=0:
            kw.append('low_qz_slit=True')
        if self.refPoints:
            kw.append('points=%r' % self.refPoints)
        if getattr(self,'refRoiFactorUsed',None):
            kw.append('roi_bad_pixel_factor=%r' % self.refRoiFactorUsed)
        if int(self.ui.pilBPCiteSpinBox.value())!=0:
            kw.append('bad_pixel_iterations=%d, bad_pixel_factor=%d' % (int(self.ui.pilBPCiteSpinBox.value()),int(self.ui.pilBPCfacSpinBox.value())))
        if script_kw(getattr(self,'refErrorModel',self.errorModel)):
            kw.append(script_kw(getattr(self,'refErrorModel',self.errorModel)))
        if getattr(self,'refMethodUsed',reflectivity.DEFAULT_PATCH_METHOD)!=reflectivity.DEFAULT_PATCH_METHOD:
            kw.append('method=%r' % self.refMethodUsed)
        from lss_core import experiment as expmod      # #379: the curve given, when not what the script gives
        out=getattr(self,'refOutputUsed','averaged')
        if out!=expmod.output_used(None,getattr(self,'refMethodUsed',reflectivity.DEFAULT_PATCH_METHOD),
                                   getattr(self,'refFactors',None)):
            kw.append('output=%r' % out)
        if out!='averaged':                            # #374: always said, so an older recipe remakes as it was
            cd=getattr(self,'refOutputCD',None)
            mode=(getattr(cd,'provenance',None) or {}).get('step_error') if cd is not None else None
            from lss_core import patching as _patching
            kw.append('step_error=%r' % (mode or _patching.step_error_mode()))
        if getattr(self,'refDoubtUsed',None) is not None:   # #621: the monitor rule, so a remake leaves out the same points
            kw.append('monitor_doubt=%r' % (self.refDoubtUsed,))
        cov=getattr(self,'refCovarianceCheckBox',None)   # the sidecars too, as Export wrote them
        save=('ref.save(%r, covariance=%r)' % (name,'sidecar')) if (cov is not None and cov.isChecked()) else ('ref.save(%r)' % name)
        lines=['ref = exp.reflectivity(%r, %s)' % (scans,', '.join(kw)),save]
        if len(self.ui.backgroundListWidget.selectedItems())>0:
            lines.insert(0,'# note: background images were subtracted in the window; scripts cannot do that yet')
        return '\n'.join(lines)

    def loadedReflectivityForErrors(self):
        """(exp, result, label) of the Ref Patch on show, rebuilt from its recipe with lss_core (the window's own
        result keeps no per-frame error parts); None when there is none or it cannot be rebuilt."""
        from lss_core import live
        if not getattr(self,'specFileName',None) or not getattr(self,'refScanList',None):
            return None
        recipe=self.recipe(self.reflectivityScript)
        if not recipe:
            return None
        key=(recipe,os.path.abspath(self.specFileName),os.path.getmtime(self.specFileName))
        if getattr(self,'_errorsLoaded',(None,None))[0]==key:
            return self._errorsLoaded[1]
        try:
            call=live.parse(recipe)
            exp=self.burnExperiment()
            _,res,used,_=live.remake(recipe,[int(s) for s in call.args[0]],exp)
        except Exception as e:                  # never a crash: the window says it is not available
            self.log.info('error contributions: the Ref Patch could not be rebuilt (%s)',e)
            return None
        got=(exp,res,'%s, scans %s (the Ref Patch on show)' % (os.path.basename(self.specFileName),listText(used)))
        self._errorsLoaded=(key,got)
        return got

    # #430 (owner, 2026-12-03: a typed Qoff or Qc "doesn't redraw immediately"): after a value typed into Qc or
    # Qoff the curve is drawn at once and its automatic save waits this long after the last one, so that typing
    # several values never waits for the workbook (0.3 s a save on NX school, more with the edge's sQz)
    REF_TYPED_SAVE_DELAY_MS=1500

    def refFieldTyped(self):
        """Enter in the Qc or Qoff field: redraw now, save later (REF_TYPED_SAVE_DELAY_MS). A new Qc fits an
        automatic Qoff, and σ_Q, again at it (#864; a typed Qoff is kept)."""
        self.refSaveDeferred=True
        try:
            self.refQoffFollowQc()
            self.updateRefPlotData()
        finally:
            self.refSaveDeferred=False

    def reflectivityFieldSettings(self):
        """The Reflectivity tab's fields that shape its reduction (#145): background offset, ROI size, Qc, Qoff,
        the normalisation factor."""
        u=self.ui
        return dict(bg_offset=str(u.refBGOffLineEdit.text()),slit=str(u.refSlitLineEdit.text()),
                    qc=str(u.refQcLineEdit.text()),qoff=str(u.refQoffLineEdit.text()),
                    norm_factor_on=bool(u.refNormFacCheckBox.checkState()!=0),norm_factor=str(u.refNormLineEdit.text()))

    def saveRefToWorkbook(self):
        if getattr(self,'refBoot',None) is not None:     # #374: saved with the bootstrap's error bars
            if getattr(self,'autoSaving',False):
                self.refBoot['save']=True
                return
            self.refWaitForErrors()
        if self.det!='Pilatus' or len(getattr(self,'refData',[]))==0 or getattr(self,'normRefData',None) is None:
            self.saveNotice('There is no reflectivity data to save yet')
            return
        self.saveToWorkbook('reflectivity',self.refWorkbookItems(),auto=getattr(self,'autoSaving',False))
        self.updateRefProvenance()      # 'saved vN' under the plot

    def refWorkbookItems(self,covariance=True):
        """The reflectivity on show as workbook items (R, and R/RF when made);
        a Ref Patch's join table goes into the settings (F96). ``covariance=False`` leaves out the covariance
        payload (#395), which the content key does not read (#430: it refits the edge's sQz)."""
        scans=self.refResultScans()
        d=np.asarray(self.normRefData,float)
        cols=['Qz','R','dR','dQz'][:d.shape[1]]
        settings=dict(command=str(getattr(self,'command','')))
        if getattr(self,'refpatchindex',0)==1 and getattr(self,'refResultJoins',None):
            settings['joins']=[dict(r) for r in self.refResultJoins]
        settings.update(self.refExportSettings())        # #286: what its export needs, without the window
        if getattr(self,'refpatchindex',0)==1 and getattr(self,'refRowBand',None):
            settings['row_band']=[list(r) for r in self.refRowBand]   # #506: the txt export's row_band column
        items=[dict(scans=scans,data=d,columns=cols,label='R',settings=settings,
                    recipe=self.recipe(self.reflectivityScript))]
        cov=self.refCovariancePayload() if covariance and getattr(self,'refpatchindex',0)==1 else None
        if cov is not None and len(cov['sigma_meas'])==len(d):
            items[0]['covariance']=cov      # #395: the factors' full covariance and each join's fit, with the R
        rrf=getattr(self,'RrfData',None)
        if rrf is not None and len(rrf) and self.ui.refRRFCheckBox.checkState()!=0:   # saved while R/RF is ticked
            r=np.asarray(rrf,float)
            items.append(dict(scans=scans,data=r,columns=['Qz','R/RF','d(R/RF)','dQz'][:r.shape[1]],label='R/RF'))
        return items

    def refExportSettings(self):
        """#286: what an export of the reflectivity on show needs that its data do not hold: the Qc and Qoff its
        R/R_F is made with, and the .ort's header (the wavelength, the first scan's date, the subphase's beta, the
        sample, the reduction in words). Kept in the saved result's settings, so that lss_core.export writes the
        same files later without the window. Never raises (a save must not fail on a header)."""
        from lss_core import timing
        out={}
        try:
            out['qc']=float(getattr(self,'refQc',None) if getattr(self,'refQc',None) is not None
                            else self.ui.refQcLineEdit.text())
            out['qoff']=float(getattr(self,'refQoff',None) if getattr(self,'refQoff',None) is not None
                              else self.ui.refQoffLineEdit.text())
        except (TypeError,ValueError):
            pass
        smear=self.refRfSmear()
        if smear:                                # #864: so that an export without the window divides by the same R_F
            out['rf_smear']=smear
        fit=getattr(self,'refEdgeFit',None)
        if self.refSigmaQUsable(fit) and getattr(self,'refEdgeFitFor',None)==self.refEdgeFitKey():
            # #864: the Qz resolution fitted with Qoff, saved with the result (also the sidecar's sqz, the .ort's sQz)
            out['qres']=dict(sigma_q=float(fit.sigma_q),sigma_q_err=float(fit.sigma_q_err),fwhm=float(fit.fwhm),
                             sigma_alpha_urad=float(fit.sigma_alpha_urad),chi2_dof=float(fit.chi2_dof),
                             qoff=float(fit.qoff),qc=float(fit.qc),energy_kev=float(fit.energy_kev),
                             method='Qres and Qoff joint fit')
        try:
            scans=self.refResultScans()
            par=self.specPar.get(min(scans),{}) if scans else {}
            par=par if isinstance(par,dict) else {}
            wl=par.get('Wavelength')
            o=dict(wavelength=float(wl) if isinstance(wl,(int,float)) and wl>0 else None,start=None,
                   sample=self.exportSample(),corrections=self.refCorrections())
            try:
                o['start']=float(timing.parse_date(par['Date']))
            except Exception:
                pass
            if o['wavelength']:
                o['qc'],o['beta']=self.refEdgeSubphase(o['wavelength'])
            out['orso']=o
        except Exception as e:
            self.log.info('the export settings of the reflectivity were not all found: %s',e,exc_info=True)
        return out

    def refExportRecord(self):
        """#286 (the owner, 2026-11-30: "what's on the screen (save it to the workbook first)"): the reflectivity
        on show as the workbook holds it. It is saved first, quietly as an automatic save is, and not again when
        the workbook already has it; then read back. Returns (lss_core.export.Record, the workbook or None); when
        the workbook cannot be written (read-only, D1), the record is made from what is on show and nothing is
        recorded."""
        from lss_core import export as exportmod
        items=self.refWorkbookItems()
        key=workbookmod.content_key('reflectivity',**items[0])
        try:
            wb=self.openWorkbook()
            rid=wb.find_content(key)
            if rid is None and not getattr(wb,'read_only',False):
                self.saveToWorkbook('reflectivity',[dict(it) for it in items],auto=True)
                self.updateRefProvenance()
                wb=self.openWorkbook()
                rid=wb.find_content(key)
            if rid is not None:
                return exportmod.Record.from_workbook(wb,rid),(None if getattr(wb,'read_only',False) else wb)
        except Exception as e:
            self.workbookCache=None
            self.log.info('export: the workbook was not used: %s',e,exc_info=True)
        return exportmod.Record.from_item('reflectivity',items[0]),None

    def refResultScans(self):
        """The scans of the reflectivity on show: those of the Ref Patch (less
        any dropped in the identical-scans window), not the scans selected
        now (TODO area I, 2026-11-22); for Analyze, the selection."""
        if getattr(self,'refpatchindex',0)==1 and hasattr(self,'refScanList'):
            return [int(n) for n in self.refScanList if n not in getattr(self,'refDroppedScans',[])]
        return sorted(int(n) for n in self.selectedScanNums)

    # ---- F96 (owner, 2026-11-23, Q-UI-B5): one line under the result saying how it was made ----

    def initRefProvenance(self):
        from PyQt5.QtWidgets import QLabel
        lab=QLabel('',self.ui.refTab)
        lab.setObjectName('refProvenanceLabel')
        lab.setStyleSheet('color: #555; font-size: 9pt;')
        addendumtip.tip(lab,'How the reflectivity on show was made: nothing to show yet.','ref.provenance')
        lay=self._layoutHolding(self.ui.splitter_2)      # under the result plot (#585: in the lower pane later)
        lay.insertWidget(lay.indexOf(self.ui.splitter_2)+1,lab)
        self.refProvenanceLabel=lab
        addendumtip.tip(self.ui.refBadPixListWidget,'The bad pixels corrected in the signal box of each frame of the Ref Patch on show.',
                        'ref.bad-pixel-list')

    def refSavedState(self):
        """(short text, sentence) on whether the result on show is in the
        workbook, read only from the workbook already in memory (opening one
        can take seconds)."""
        cached=getattr(self,'workbookCache',None)
        try:
            if not cached or cached[0]!=self.workbookPath():
                return '','Saved: not checked (the workbook has not been opened in this session).'
            items=self.refWorkbookItems(covariance=False)     # #430: not in the content key, and slow
            wb=cached[2]
            rid=wb.find_content(workbookmod.content_key('reflectivity',**items[0]))
        except Exception as e:
            return '','Saved: not checked (%s).' % e
        if rid is None:
            return 'not saved','Saved: no, this result is not in the workbook %s.' % os.path.basename(cached[0])
        row=next((r for r in wb.results('reflectivity') if r['id']==rid),{})
        return ('saved v%s' % row.get('version','?'),
                'Saved: %s v%s (id %s) in %s.' % (row.get('label') or 'R',row.get('version','?'),rid,os.path.basename(cached[0])))

    def refProvenance(self):
        """(line, tooltip) for the reflectivity on show: method, error model,
        absorber model, scans, dropped points, saved version (Q-UI-B5)."""
        if len(getattr(self,'refData',[]))==0:
            return '','How the reflectivity on show was made: nothing to show yet.'
        parts,tip=[],['How the reflectivity on show was made:']
        patched=getattr(self,'refpatchindex',0)==1 and hasattr(self,'refScanList')
        if patched:
            scans=[n for n in self.refScanList if n not in getattr(self,'refDroppedScans',[])]
            joins=getattr(self,'refResultJoins',[]) or []
            method=getattr(self,'refMethodUsed',None) or self.refPatchMethod()
            if len(scans)<2:
                parts.append('one scan, no joins')
                tip.append('Ref Patch of one scan: nothing to join.')
            else:
                known=sum(1 for r in joins if r.get('source')=='known ratio')
                parts.append('%s patch%s' % (method,', %d known ratio%s' % (known,'s' if known!=1 else '') if known else ''))
                tip.append('Ref Patch, %s fit at each join (Reduction options); the joins:' % method)
                tip+=['  '+t for t in self.refJoinsText(joins).split('\n') if t] or ['  (not recorded)']
        else:
            scans=[]
            parts.append('Analyze, point by point')
            tip.append('Analyze: one Qz point at a time from the Qz list, no joins.')
        em=getattr(self,'refErrorModel',None) or self.errorModel
        parts.append('budget errors' if em.budget else 'legacy errors')
        tip.append('Errors: %s.' % em.describe())
        ab=getattr(self,'refAbsorberUsed',None) or self.absorberModel()
        if isinstance(ab,absorbers.Foils):
            parts.append('calibrated foils')
            tip.append('Absorbers: the calibrated foils (File > Preferences), as in use when the patch was made.')
        else:
            parts.append('absfac %s' % ab)
            tip.append('Absorbers: absfac^n with absfac %s (the Absorber factor field), as in use when the patch was made.' % ab)
        if patched:
            parts.append('scans %s' % listText(scans))
            extra=[]
            if getattr(self,'refDroppedScans',None):
                extra.append('dropped in the identical-scans window: %s' % listText(self.refDroppedScans))
            if getattr(self,'refMerged',None):
                extra.append('repeats merged: %s (%s)' % ('; '.join(listText(g) for g in self.refMerged),
                             'ΣN/ΣM' if getattr(self,'refRepeatsUsed','monitors')=='monitors' else 'legacy mean'))
            if getattr(self,'refPoints',None):
                extra.append('only some frames of scan%s %s' % ('s' if len(self.refPoints)>1 else '',listText(sorted(self.refPoints))))
            tip.append('Scans: %s%s.' % (listText(scans),'; '+'; '.join(extra) if extra else ''))
            fl=getattr(self,'refFlags',[]) or []
            nc=len({(f['scan'],f['frame']) for f in fl if f['kind']=='centre'})
            nb=len({(f['scan'],f['frame']) for f in fl if f['kind']=='badpix'})
            nr=len({(f['scan'],f['frame']) for f in fl if f['kind']=='band'})
            if nc or nb or nr:
                tip.append('Checks: beam centre more than 2 px off in %d frame%s (open squares), corrected bad pixels '
                           'in the signal box in %d frame%s (crosses), half or more of the box a band along the row '
                           'in %d frame%s (open circles; #506, kept as measured).'
                           % (nc,'s' if nc!=1 else '',nb,'s' if nb!=1 else '',nr,'s' if nr!=1 else ''))
            nd=sum(len(d) for v in getattr(self,'refDrops',{}).values() for d in v)
            parts.append('%d point%s dropped' % (nd,'s' if nd!=1 else '') if nd else 'no points dropped')
            nm=len(getattr(self,'refMaskUsed',[]) or [])
            if nm:
                parts.append('%d masked' % nm)
                tip.append('Masked (left out from the start, kept in the workbook; Restore all in the patch window): %s.'
                           % ', '.join('S%d pt %d' % (a,b) for a,b in self.refMaskUsed))
        saved,said=self.refSavedState()
        if saved:
            parts.append(saved)
        tip.append(said)
        return ' · '.join(parts),'\n'.join(tip)

    def updateRefProvenance(self):
        lab=getattr(self,'refProvenanceLabel',None)
        if lab is None:
            return
        try:
            line,tip=self.refProvenance()
        except Exception as e:          # a description must never break the plot it describes
            self.log.info('provenance line: %s',e,exc_info=True)
            line,tip='','How the reflectivity on show was made: not known (%s).' % e
        lab.setText(line)
        addendumtip.tip(lab,tip,'ref.provenance')
