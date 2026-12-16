"""File > Preferences, built from one table (#465 plan 3; spec C2).

GROUPS and ROWS are the dialog: a new option is one Row, and one entry in set_preference's BEFORE_SAVE or
AFTER_SAVE if the window must act on it at once. Its key goes in lss_core.preferences.DEFAULTS (or
OPTIONAL), or it is not kept at a restart (tests/test_preferences_kept.py); a preference set elsewhere in the window
goes in NOT_IN_DIALOG (tests/test_prefsdialog.py). Two tests change with a new option, deliberately: its key joins
the stored dict of tests/test_gui_preferences.py::test_settings_are_saved_and_read_back, and the dialog's
fingerprint is rewritten (LSS_UPDATE_PREFS_DIALOG=1, tests/test_gui_preferences_table.py), or that test fails.

ROWS are in the order the controls are made, which is the dialog's tab order: column 2's groups, then column 3's,
then column 1's Reduction options (#479 moved the groups, not the order). Short labels; the explanations are in
the tooltips (rule 9).
"""
from dataclasses import dataclass

from PyQt5.QtCore import QRect, QSize, Qt
from PyQt5.QtGui import QPalette
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
                             QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QScrollArea, QStyle, QStyleOptionButton, QStyleOptionFocusRect,
                             QStylePainter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from lss_core import absorbers, display, images
from lss_core import preferences as prefs_store


class WrappingCheckBox(QCheckBox):
    """A check box whose text wraps at about 16 character heights instead of making its column as wide as the
    longest sentence (#479). Same text, tooltip and signals as a QCheckBox; only its size hint and its drawing
    differ."""

    def _wrapWidth(self):
        return 16*self.fontMetrics().height()

    def _label(self):
        opt=QStyleOptionButton()
        self.initStyleOption(opt)
        st=self.style()
        indicator=(st.pixelMetric(QStyle.PM_IndicatorWidth,opt,self)
                   +st.pixelMetric(QStyle.PM_CheckBoxLabelSpacing,opt,self))
        return opt,indicator

    def _textSize(self,width):
        fm=self.fontMetrics()
        r=fm.boundingRect(QRect(0,0,max(10,width),100000),int(Qt.AlignLeft|Qt.TextWordWrap),self.text())
        return r.width(),r.height()

    def sizeHint(self):
        opt,ind=self._label()
        tw,th=self._textSize(min(self._wrapWidth(),self.fontMetrics().horizontalAdvance(self.text())+1))
        return QSize(ind+tw+4,max(th,self.style().pixelMetric(QStyle.PM_IndicatorHeight,opt,self))+4)

    def minimumSizeHint(self):
        return self.sizeHint()

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self,w):
        opt,ind=self._label()
        return max(self._textSize(w-ind-4)[1],self.style().pixelMetric(QStyle.PM_IndicatorHeight,opt,self))+4

    def paintEvent(self,event):
        p=QStylePainter(self)
        opt,_ind=self._label()
        text=opt.text
        opt.text=''
        opt.state&=~QStyle.State_HasFocus      # the focus frame goes round the text below, not round the box
        p.drawControl(QStyle.CE_CheckBox,opt)
        r=self.style().subElementRect(QStyle.SE_CheckBoxContents,opt,self)
        self.style().drawItemText(p,r,int(Qt.AlignLeft|Qt.AlignVCenter|Qt.TextWordWrap),self.palette(),
                                  self.isEnabled(),text,QPalette.WindowText)
        if self.hasFocus():     # the keyboard focus, as QCheckBox draws it round its text
            focus=QStyleOptionFocusRect()
            focus.initFrom(self)
            focus.rect=self.style().itemTextRect(self.fontMetrics(),r,int(Qt.AlignLeft|Qt.AlignVCenter|Qt.TextWordWrap),
                                                 self.isEnabled(),text).adjusted(-1,-1,1,1)
            focus.backgroundColor=self.palette().color(QPalette.Window)
            p.drawPrimitive(QStyle.PE_FrameFocusRect,focus)


class FittingScrollArea(QScrollArea):
    """A scroll area that asks for the size of its content (a QScrollArea asks for 36 x 24 character heights)
    so that a dialog around it fits its content, and scrolls only where the screen is smaller (#479)."""

    def sizeHint(self):
        w=self.widget()
        if w is None:
            return super().sizeHint()
        h=w.sizeHint()
        return QSize(h.width()+2*self.frameWidth(),h.height()+2*self.frameWidth())


@dataclass(frozen=True)
class Group:
    title: str           # the QGroupBox's title
    column: int          # 0, 1 or 2 (#479)
    layout: str          # 'vbox', 'grid' or 'form' (a form puts each label above its field)
    name: str = ''       # objectName, and the dialog's attribute of that name
    tip: str = ''


@dataclass(frozen=True)
class Row:
    key: str             # the preference the control writes ('' for a label)
    kind: str            # 'check', 'combo', 'spin', 'line', 'label' or 'custom'
    group: str           # its Group's title
    label: str = ''      # a check box's or a label's text; in a form, the label of a combo, spin or line row
    tip: str = ''
    name: str = ''       # objectName, and the dialog's attribute of that name
    items: tuple = ()    # combo: ((text, data), ...)
    spin: tuple = ()     # spin: (minimum, maximum, step, decimals, suffix)
    cell: tuple = ()     # grid: (row, column) or (row, column, row span, column span)
    read: str = ''       # a window method giving the value shown ('' : window.prefs[key], else DEFAULTS[key])
    write: str = 'setPreference'   # the window method a change calls: setPreference(key, value),
                                   # setMapPreference(key, value), or setNgui(on)
    enabled_by: str = '' # the objectName of a check box, made before, that enables this control
    wrap: bool = False   # label: word wrap
    build: str = ''      # custom: its builder in BUILDERS


GROUPS = (
    Group('Absorber foils', 1, 'vbox'),
    Group('Ref Patch', 1, 'grid'),           # two rows: a column of the dialog is not as wide as the row of four was
    Group('Reflectivity errors', 2, 'vbox'),    # #597: in the middle column (1) the dialog was too tall on the portrait monitor
    Group('Fluorescence detector', 1, 'grid',
          tip=('Multi-element detector (7-element Xspress3): the elements summed into one spectrum per '
               'point, for plotting and reduction. EXAFS sums all seven; XFNTR uses the central one. '
               'Single-element files are not affected. The 7-element detector corrects its own dead time; '
               'the 1-element one is corrected here by real/live time (#@CTIME).')),
    Group('Saving', 2, 'vbox',
          tip=('The Save buttons store results in this SPEC file\'s workbook (<SPEC file>_reader.xlsx in the output '
               'folder: sheets Scans, Saved, Data, Fits, Trends, Maps, Settings). Export still writes the usual text files.')),
    # F25, #148: the owner the .ort files name (owner, 2026-11-27)
    Group('ORSO header', 2, 'form',
          tip=('The owner the ORSO files (<name>.ort, Reflectivity Export with "+ ORSO") name in their '
               'header: typed once, kept between sessions; blank until then. The sample\'s name comes from '
               'the series macro.')),
    Group('Layout', 2, 'vbox'),
    # #415 (owner, 2026-12-03: "We can display data faster and less accurate and save data and figures using
    # the accurate processing"): the maps' resampling on screen and in saved figures
    Group('Plotting', 2, 'form', name='prefPlottingGroup'),
    Group('Reduction options', 0, 'form', name='prefReductionGroup',
          tip=('Which path an action takes where the program has a legacy one and a new one (owner, 2026-11-23, '
               'Q13: nothing is removed). Ctrl+click on Ref Patch or on Fit lines runs the other path once and '
               'says so in the Messages pane (F86).')),
    # #601 (owner, 2026-12-12: "level 2 as default, with global preference settable (thresholds, thresholds used)";
    # level 1 the default since 2026-12-15, the owner's menu)
    Group('Monitor doubt', 0, 'grid', name='prefMonitorDoubtGroup',
          tip=('Points where the monitor or the detector misbehaved, left out of every reduction that applies the '
               'rule (lss_core.monitordoubt): Monc against Monp (Monp is upstream of S1), and the detector\'s own '
               'witness (the elastic in the MCA spectra; a reflectivity scan\'s background boxes). A slit, gain or '
               'absorber change between scans flags nothing. The level picks which tests leave a point out; the '
               'button sets the tests used and their thresholds.')),
)

ROWS = (
    Row('calibrated_foils', 'check', 'Absorber foils', 'Calibrated foils', name='prefCalibratedCheckBox',
        tip=('Use the measured foil thicknesses below instead of 50 um Al per unit, at %.2f-%.2f keV, '
             'when "from E" is ticked. Measured: %s. Elsewhere, or unticked: 50 um Al per unit '
             '(NIST SRD 126).' % (absorbers.CAL_RANGE_KEV+(absorbers.CAL_PROVENANCE,)))),
    Row('', 'custom', 'Absorber foils', build='foil_table'),
    Row('', 'label', 'Absorber foils', '%.2f-%.2f keV' % absorbers.CAL_RANGE_KEV, name='prefFoilRangeLabel',
        tip=('Energies where the calibration is used, with the mu/rho of Al at the energy: every energy of the '
             'Al foils (owner, 2026-12-02; was 9.70-10.30 keV). Measured at 10 keV; checked on the scatter '
             'of energy scans at 7.1-7.8 keV.')),
    Row('patch_auto_known_ratio', 'check', 'Ref Patch', 'Known ratio when fit error >', name='prefPatchAutoCheckBox',
        cell=(0, 0),
        tip=('At a join, use the absorber ratio of the calibrated foils instead of the fitted patch '
             'factor when the fit error is above this, the ratio is at least twice as precise '
             '(its error is 3.2 times larger when the overlap is at Qz >= 0.25 1/A), '
             'Monc/Monp shows no slit change across the join, and the two agree within 3 sigma. '
             'The patch window shows the choice and can undo it.')),
    Row('patch_threshold_percent', 'spin', 'Ref Patch', name='prefPatchThresholdSpinBox',
        spin=(0.1, 100.0, 0.5, 1, ' %'), cell=(0, 1), enabled_by='prefPatchAutoCheckBox',
        tip='Relative error of the fitted patch factor above which the known ratio is used'),
    Row('patch_foil_prior', 'check', 'Ref Patch', 'Foil prior', name='prefPatchFoilPriorCheckBox', cell=(1, 0),
        tip=('Joint fit: at each join, combine the fitted factor with the absorber ratio of the calibrated '
             'foils, each weighted by its error (on by default since 2026-12-02, owner, #395). Not across '
             'a slit change (Monc/Monp moved by more than 3 %, or no Monp), nor where the fit and the '
             'foils disagree by more than 3 sigma: there the fit alone is used. On real series it moves '
             'the factor by more than 1 sigma at 2.4 % of joins and lowers the last scan\'s level error '
             'from 1.96 % to 1.72 % (docs/studies/ref_patch_real). The join table says "joint + foils" '
             'where it was used; the covariance sidecar carries the foils\' shared errors.')),
    Row('patch_between_scans', 'check', 'Ref Patch', 'Between-scan error', name='prefPatchBetweenScansCheckBox',
        cell=(2, 0, 1, 2),
        tip=('Joint fit: add to each join\'s factor error the step that real joins show between two scans '
             'and that the overlap fit cannot see (DATA_NEEDS 17c, docs/studies/excess_remedy_real/joins). '
             'It is a step from one spot to another, so it depends on whether the sample moved between the '
             'scans (Sample_X or Tilt, #375), and on whether the slope changed across the join (the join '
             'table\'s "slope changes"): moved with a changed slope, 3.3 % at Qz 0.05-0.25 1/A when the '
             'overlap points are a minute or more apart and 12 % above 0.25; moved otherwise, 0.80 % and '
             '5.6 %; not moved, none below 0.25 and 5.6 % above; '
             'none below 0.05 either way. The errors grow; the values barely change (about 1e-4 of R '
             'after a second stepped join, whose overlap fit is weighted by the wider errors). The script '
             'line says between_scans=True; Help, Error contributions, "Between scans" explains it. On by '
             'default since 2026-12-08 (#520; off before). Either way the covariance sidecar gives this step '
             'as its optional term "between_scan" (in the patch when this is on, offered when off) so a '
             'fit can switch it on or off (#375); its tails are heavier than a Gaussian\'s.')),
    # the Reduction options' two combos are made here, as before #479 moved them (Q-UI-B4): the tab order
    Row('ref_patch_method', 'combo', 'Reduction options', 'Reflectivity patch', name='prefPatchMethodComboBox',
        items=(('Joint fit', 'joint'), ('Legacy fit', 'legacy')), read='refPatchMethod',
        tip=('How the scale factor at a join is fitted. Joint fit (default since 2026-11-22): one smooth '
             'curve in ln(R/R_F) through both scans, the factor fitted with it, from the overlap and up to '
             '2 points either side; where its chi-squared is poor (p < 0.7) the window shrinks and the '
             'order rises until it fits, otherwise its error is inflated. Unbiased where the legacy fit '
             'is not (+5.5 % on a thick film\'s fringes, P1) and with honest errors (the legacy ones are '
             '1.1-4.8 times too small), measured on synthetic scans '
             '(tests/tools/ref_patch_gauntlet.py). Legacy fit: scan b interpolated at the overlap points '
             'and one ratio fitted, as before; it reproduces older files exactly. Ctrl+click on Ref Patch '
             'uses the other fit once.')),
    Row('ref_patch_output', 'combo', 'Reduction options', 'Reflectivity output', name='prefPatchOutputComboBox',
        items=(('Stitched', 'stitched'), ('Every point', 'points'), ('Averaged chain (legacy)', 'averaged')),
        read='refPatchOutput',
        tip=("The curve Ref Patch gives, for the plot, the workbook and Export (the data files and the "
             "covariance sidecar alike). Stitched (default since 2026-12-03, owner, #379): every join's "
             "factor is fitted first, then every measured point is scaled by its scan's factor, and points "
             "at the same Qz are averaged by their inverse variance; the error column is the square root "
             "of the covariance diagonal. It is the only output whose errors and correlations both come out "
             "right (synthetic plans: the averaged chain's overlap points scatter 1.13-1.32 times more "
             "than their sidecar says). Every point: the same, with every point kept as measured, so the "
             "overlaps hold both scans' points (owner, #341). Averaged chain: each scan is merged into the "
             "curve so far, its overlap points averaged with the next scan interpolated, as before "
             "2026-12-03. The patch window always steps through the averaged chain; the output is made when "
             "it finishes. The legacy fit and known ratios always give the averaged chain (a message says "
             "so). The script line says output=.")),
    Row('', 'label', 'Reflectivity errors', 'One count more per box below', wrap=True),
    Row('ref_low_background', 'spin', 'Reflectivity errors', name='prefLowBackgroundSpinBox',
        spin=(0.0, 100.0, 0.5, 1, ' background counts per box'), read='lowBackground',
        tip=('Budget errors (#448, 2026-12-04): when a reflectivity point\'s two background boxes hold '
             'fewer than this many counts each on average, each of its three boxes gets one count more '
             'in its counting error, sqrt(S+1 + (L+1 + R+1)/4). Today\'s error bar alone covers the '
             'truth 30-60 % of the time below 1 count per box and 64 % at 3 (aim 68 %), and is 0 when '
             'all three boxes are empty; with the count added it covers 65-69 %. Default 3.5: a mean '
             'of 3 counts is in, 3.5 is out. 0 turns it off. Values never change, only errors; the '
             'legacy model ignores it. Tools, Reflectivity patching, "ref_low_counts" makes the '
             'figures (docs/studies/ref_low_counts).')),
    Row('mca_channels', 'custom', 'Fluorescence detector', build='mca_channels'),
    Row('mca_elements', 'check', 'Fluorescence detector', 'Per-element fits', name='prefMcaElementsCheckBox',
        cell=(2, 0, 1, 7),
        tip=('On (default): the MCA tab gets a row to choose the detector elements for this SPEC file (saved in its '
             'workbook, with the Preferences elements above as the default) and four view switches, and Fit lines '
             'fits the sum first and draws it, then each chosen element. Single-element files are not affected. The numbers of the sum, the "fluorescence" workbook rows and '
             '_flu.txt are the same as with this off; the elements add the workbook kind "fluorescence elements" and '
             'the export files _flu_combined.txt and _flu_elements.txt. The method is the fit code\'s '
             '(lss_core.fitcore.elements, xrf-fitbench#50): at every point the sum\'s line is fitted with nothing '
             'held, then each element\'s line is started from it and fitted free too, weighted by the files\' '
             'dead-time factors. An element\'s intensity is its line\'s area over its own channel width; the combined '
             'result is the elements\' intensities added, errors in quadrature. The method is named in every view and '
             'file. Stop fitting while the elements are fitted stops only them: the sum stays. On by default since it '
             'passed the test on real seven-element runs (owner, 2026-12-10).')),
    Row('save_asks_note', 'check', 'Saving', 'Ask for a note on every Save', name='prefSaveNoteCheckBox',
        tip=('On (default): every Save asks for a short note, kept with that version in the workbook (Saved '
             'sheet); Shift-click a Save button to save without asking. Off: never asks; Shift-click asks.')),
    Row('auto_save', 'check', 'Saving', 'Save every reduction automatically', name='prefAutoSaveCheckBox',
        tip=('On (default; owner, 2026-11-22): whenever a reduction is carried through (reflectivity '
             'patch, line cut or its fit, GID map or GID cut, MCA sum, line fit or merge, burn test) its '
             'result is saved into the workbook without a question, marked "auto" in the Saved sheet\'s '
             'origin column; an identical result is not stored twice. The Save buttons still save a '
             'version with a note. Off: only the Save buttons save.')),
    Row('restore_workbook_settings', 'check', 'Saving', 'Restore a file\'s settings when it is opened',
        name='prefRestoreSettingsCheckBox',
        tip=('On (default; owner, 2026-11-27, #145): opening a SPEC file applies the settings its '
             'workbook recorded at the last save: the Reflectivity fields (background offset, ROI size, '
             'Qc, Qoff, norm factor), the absorber factor, Monc gain and per-photon mode, the error and '
             'monitor model, the GID parameters and the fit options. One message lists the ones that '
             'changed, old -> new. Several of them change output numbers. Off: a file opens with the '
             'current settings.')),
    Row('orso_owner_name', 'line', 'ORSO header', 'Name', name='prefOrsoNameLineEdit',
        tip='Written as the owner\'s name in the ORSO header of every .ort file.'),
    Row('orso_owner_affiliation', 'line', 'ORSO header', 'Affiliation', name='prefOrsoAffiliationLineEdit',
        tip='Written as the owner\'s affiliation in the ORSO header of every .ort file.'),
    Row('ngui', 'check', 'Layout', 'ngui (new layout, prototype)', name='prefNguiCheckBox', write='setNgui',
        tip=('Opens a second window beside this one: a non-functional sketch of the proposed new layout '
             '(tabs by workflow, the selection panel at full height, panes under the tabs). Its controls '
             'are disabled placeholders whose tooltips say where each control is today; nothing in it '
             'reads or reduces data, and this window is unchanged. Unticking closes it. Off by default '
             '(F82; docs/gui/prototype.md).')),
    Row('state_badges', 'combo', 'Layout', name='prefBadgesComboBox',
        items=(('State badges: on', 'on'), ('State badges: when not default', 'when_not_default'),
               ('State badges: off', 'off')),
        tip=('The badges at the right of the status bar: error model, monitor normalisation and '
             'reflectivity patch method (F85). "When not default" shows only those changed from '
             'their defaults; a changed one is drawn amber either way. Clicking a badge opens its '
             'setting.')),
    Row('map_display', 'combo', 'Plotting', 'Maps on screen', name='prefMapDisplayComboBox',
        items=(('Fast (pixels as they are)', 'fast'), ('Smooth (bicubic)', 'smooth')), write='setMapPreference',
        tip=('How the GID map and the GISAXS view are resampled onto the screen. Fast '
             '(default since 2026-12-03, #415): each map pixel drawn as it is, the quickest draw (on the '
             'NX GID map 0.17 s instead of 0.24 s). Smooth: bicubic interpolation between map pixels, '
             'the look before; it smooths the picture and adds no information. Only the picture changes: '
             'exported data, cuts and fits read the map\'s numbers either way. The Pilatus frames are '
             'always drawn pixel by pixel (pixels are data, Q-IMG-8).')),
    Row('map_export', 'combo', 'Plotting', 'Maps in saved figures', name='prefMapExportComboBox',
        items=(('Smooth (bicubic)', 'smooth'), ('Pixels as they are', 'fast'),
               ('As on screen', display.MAP_EXPORT_AS_SHOWN)), write='setMapPreference',
        tip=('How the GID map and the GISAXS view are resampled in a figure saved with Save image… below '
             'the Pilatus view: Smooth (default, '
             'bicubic, the look before #415), pixels as they are, or as on screen. The saved file takes '
             'its time once; the screen keeps the fast draw. Exported data (text, workbook) never pass '
             'through this: they are the map\'s numbers.')),
    Row('plot_line_weight', 'combo', 'Plotting', 'Line weight', name='prefPlotLineWeightComboBox',
        items=(('Thin (1.6)', '1.6'), ('Medium (2.0, default)', '2.0'), ('Heavy (2.5)', '2.5'),
               ('Heavier (3.0)', '3.0')),
        tip=('How heavy the lines of the 1D plots are (owner, 2026-12-09): the data lines, error bars, fit and '
             'reference lines, on screen and in the figures saved from them. The weight scales them all together; '
             'the default is 2.0 (the atlas style with lines 60 % heavier than its prototype), 1.6 the thinner look '
             'before. The MCA spectra panel and the images keep their own widths, and the widths set per curve in '
             'Plot options still win. Plots in the tabs are redrawn; the ROI close-up and the plots in other windows take it at '
             'their next draw. Only the drawing changes, no number.')),
    Row('sum_all_legacy_average', 'check', 'Reduction options', 'Sum All: average of normalised frames (legacy)',
        name='prefSumAllLegacyCheckBox',
        tip=('Off (default): Sum All adds the counts and the monitors, then normalises once, Sigma N / Sigma M '
             '(owner, 2026-11-23; F91). On: the mean of the frames each normalised alone, as before.')),
    Row('repeats_legacy_average', 'check', 'Reduction options', 'Ref Patch repeats: average (legacy)',
        name='prefRepeatsLegacyCheckBox',
        tip=('Off (default): repeated reflectivity scans merged in Ref Patch add their counts and monitors, then '
             'normalise once, Sigma N / Sigma M (owner, 2026-11-23; F81). On: the equal-weight mean, as before.')),
    Row('gisaxs_raw_counts', 'check', 'Reduction options', 'GISAXS: raw counts (legacy)',
        name='prefGisaxsRawCheckBox',
        tip='Off (default): GISAXS sums frames per Monc (Sigma N / Sigma M, F91). On: the raw counts, as before.'),
    Row('pilatus_ff_legacy', 'check', 'Reduction options', 'PILATUS3: as camserver stored, sqrt errors (legacy)',
        name='prefPilatusFfLegacyCheckBox',
        tip=('Off (default since 2026-12-03, #390, #388): frames of a PILATUS3 whose camserver flat field the '
             'reader has (the 200K, S/N 2-0325, at 4.5 keV) get that flat field exactly: FF x round(stored / q). '
             'Camserver stores round(q x c) with q the flat field on a 1/1024 grid, so below 34-171 counts per '
             'pixel (every count at the module edge) its rounding leaves the flat field unapplied: low-count '
             'pixels read up to 1.5 % off (+59 % at the module edge), about +0.3 % for a specular box. Each '
             'pixel\'s error then follows camserver\'s arithmetic: the counts the counter saw (before the rate '
             'correction), times the correction\'s slope and the flat field, instead of sqrt(value): -1 % to '
             '+1.4 % per pixel on NX, +1.7 % at the critical angle where the rate correction is largest. A '
             'saturated pixel keeps sqrt(value) (its value is a lower bound). On: the values as stored and '
             'sqrt(value) errors, as before. Applies to frames read after the change.')),
    Row('ref_keep_saturated', 'check', 'Reduction options', 'Ref Patch: keep points with saturated pixels',
        name='prefRefKeepSaturatedCheckBox',
        tip=('Off (default since 2026-12-03, #388): a point whose signal or background box holds a saturated '
             'PILATUS3 pixel (a full counter, found from the camserver header and flat field of the frame: '
             'Count_cutoff, and below it where the flat field is under 1) is left out before the patch, with a '
             'message: its value is a lower bound, so it would pull the scale factors and fits. Restore all in '
             'the patch window brings such points back. On: they are kept, as before. Frames without a '
             'camserver flat field in the reader, and the legacy PILATUS3 reading, never flag a point.')),
    Row('mca_fit_legacy', 'check', 'Reduction options', 'Fluorescence fit: legacy Fit dialog',
        name='prefMcaFitLegacyCheckBox',
        tip=('Off (default): the MCA tab\'s Fit lines runs the line fit (lss_core.fitcore.peaks), and the legacy Fit, Fit All '
             'and Accept buttons are hidden. On: Fit runs the legacy fit dialog, and those buttons show (owner, '
             '2026-11-23: one Fit action, the switch picks).')),
    Row('mca_fit_data_weights', 'check', 'Reduction options', 'Fit lines: data weights (legacy)',
        name='prefMcaFitDataWeightsCheckBox',
        tip=('Off (default since 2026-11-24): Fit lines fits each spectrum\'s line heights by Poisson maximum '
             'likelihood, the model weighting the points (F90 P1; synthetic, study B: unbiased from about 60 '
             'counts, within 0.2 % of the old weighting at 10^4). On: least squares weighted by each spectrum\'s '
             'error bars, as before; that reads a weak line low by about 19 counts (-23 % at 100 counts, -5 % '
             'at 400; docs/reports/mca_fit_demo.md).')),
    Row('mca_pymca_beside', 'check', 'Reduction options', 'Fit lines: PyMca beside (SNIP 0.15 keV)',
        name='prefMcaPymcaCheckBox',
        tip=('Off (default). On: Fit lines also fits each spectrum with PyMca (a SNIP background 0.15 keV wide, '
             '15 channels of 10 eV and as many more as the detector\'s channels are finer; the whole line '
             'family at PyMca\'s ratios, scatter and escapes; the element named from the line fitted) and '
             'shows the main line\'s area beside the reader\'s fit, the same quantity: Kα1 + Kα2 (or Lα), not '
             'the family\'s (#352: Cu K\'s family is 1/0.88 of its Kα doublet; on a synthetic Cu K spectrum '
             'with 5 eV channels a fixed 15 channels read more than 10 % low, the strip in keV within 2.5 % '
             'of 10 eV channels). Triangles, "PyMca" in the list, '
             '_flu_pymca.txt. The reader\'s fit stays the value plotted, merged and exported. Why (the tuned '
             'shootout, C78): on real scatter PyMca SNIP 15 is as accurate as the reader\'s fit (25 of 96 '
             'conditions each), better with real line shapes and at 6.1 keV, worse at 10 keV (0 of 16), and '
             'its error bars are up to about 1.4x too small; on synthetic spectra the reader\'s fit leads. '
             'Needs PyMca5 installed. Owner, 2026-11-29: an option only.')),
    Row('mca_pymca_each', 'check', 'Reduction options', 'PyMca beside: each spectrum alone',
        name='prefMcaPymcaEachCheckBox',
        tip=('Off (default): PyMca beside fits with the series step, as the reader does: its fit of the series\' '
             'sum fixes the line shapes and the continuum, and each spectrum gets the amplitudes (the '
             'like-for-like shootout, C83: on real scatter 30 of 96 conditions accurate, honest error bars). '
             'On: each spectrum fitted alone (C78: 25 of 96). Use it for series where the line changes a lot, '
             'as an XFNTR curve, where the series step reads the worst point up to 27 % off against 9 % alone '
             '(owner, 2026-11-29: both offered, the series step the default).')),
    Row('mca_fit_recommended', 'check', 'Reduction options', 'Choose the fit method from the conditions',
        name='prefMcaFitRecommendedCheckBox',
        tip=('Off (default): Fit lines runs the reader\'s fit as set above. On: Fit lines first recognises the '
             'spectra\'s conditions (counts, distance from the excitation scatter, the detector, the energy '
             'scale, whether the series changes) from the data, the line, the noise setting, the beam energy '
             'and the escape setting, then looks up the fit bench\'s rule table (built from the bench\'s tuning '
             'half; docs/studies/fitbench/rules.md) for the experiment type (one spectrum: a single spectrum; '
             'spectra whose Qz varies: an XFNTR curve; else a series in time), and tries its choice, then its '
             'fallbacks in order, running the first that is one of the reader\'s own fits (width from the '
             'detector or the sum, escapes stripped or not, Poisson or data weights). A fit with the width '
             'from the detector is used only once you have set the detector noise in the Fit options (the '
             'default 0.12 keV is an assumption; until then the detector is not recognised either). The '
             'Bayesian and template fits, PyXRF and tuned PyMca are not in the reader (a template fit also needs '
             'a measured blank), so each cell of the table ends with the best of the reader\'s own fits by the '
             'same rule; only where that too fails does the reader\'s fit as set run. The type, the method, what '
             'was tried and why are in the fit list\'s tooltip; the Script recipe records the fit that ran, with '
             'the table\'s error scale where it is not 1. It is off by default (the owner, 2026-12-06, #485, after '
             'the comparison of #484: on the 10 keV water blanks its series read worse than the reader\'s fit, '
             '#488). The table is the one this version ships. Its score '
             'on the bench\'s held-out half '
             'is in docs/studies/fitbench/recommender.md, the row "the reader\'s option" '
             '(recommender:type=.../reader=1, which runs this same function); the row "the bench\'s recommender" '
             'runs methods the reader does not have.')),
    Row('burn_legacy_tab', 'check', 'Reduction options', 'Burn test: show the Legacy tab',
        name='prefBurnLegacyCheckBox',
        tip=('Off (default): the burn dialog shows its Trends tab only. On: also its Legacy tab, the original plots '
             '(owner, 2026-11-23, Q-BURN-4). The REF button and the GID list still open it.')),
    Row('worker_processes', 'check', 'Reduction options', 'Fits on worker processes',
        name='prefWorkerProcessesCheckBox',
        tip=('On (default, #424): many small fits run on worker processes that start in the background when '
             'the program opens: the burn test\'s frames, and the 100 replicates of the σ_Q bootstrap that '
             'the reflectivity export\'s covariance and its error budget make (#411). Several at once (each '
             'fit runs in Python, so threads '
             'cannot share them out; on 4 warm processes such fits ran 3.8x faster). The numbers are the same, '
             'bit for bit, and come back in order, so the burn\'s plots fill in as before. Each process holds '
             'its own numpy and scipy, about 60-100 MB. How many: the CPUs less one, at most 4; the variable '
             'LSS_READER_PROCESSES sets another number (0: none). Off: these fits run one by one in the '
             'window\'s own process and the worker processes are stopped.')),
    Row('monitor_doubt', 'custom', 'Monitor doubt', build='monitor_doubt',
        tip='The monitor rule (#601): its level, tests and thresholds, kept as the preference monitor_doubt. Every '
            'reduction of the window and the Experiment layout takes it (Ref Patch, Fit lines and Sum All, GID '
            'Patch, burn tests, EXAFS; not the legacy patch) and writes it into its recipe, so a remake leaves out '
            'the same points; which points were left out, and why, is said in Messages (#621)'),
)

# the preferences the window sets elsewhere: key -> where (tests/test_prefsdialog.py)
NOT_IN_DIALOG = {
    'ref_qoff_mode': 'Reflectivity tab, the Qoff mode (refQoffModeChanged)',
    'live_on_open': 'the Live box (setupLive)',
    'peak_fit': 'the line cuts\' Fit options dialog (buildCutFitDialog)',
    'mca_fit': 'the MCA Fit options panel (views/mcapresetpanel.py, through mcaPresetApply)',
    'export_orso': 'Reflectivity Export, "+ ORSO" (setupRefCovarianceBox)',
    'live_interval_s': 'nowhere: the default, read by the live updates',
    'burn': 'the burn dialog\'s options (burnOptionsChanged)',
    'select_whole_series': 'the scan list\'s whole-series box (setupSeriesBox)',
    'mca_line_options': 'the MCA Fit options panel (views/mcapresetpanel.py, through mcaPresetApply)',
    'panes_shown': 'the View menu\'s panes (rememberPane)',
    'pil_display': 'the Pilatus frames display (pilSaveDisplay)',
    'fit_residuals': 'the residual panels (setFitResiduals)',
    'plot_options': 'each tab\'s Plot options (setPlotOptions)',
    'export_folder': 'Reflectivity Export\'s folder (saveRefData)',
    'export_all_formats': 'File > Export all (exportAllRun)',
    'mca_range': 'the MCA tab\'s Range field (keepMcaRange)',
    'mca_split': 'the MCA tab\'s splitter (setupMcaLayout)',
    'splitter_sizes': 'the tabs\' other splitters, dragged (keepSplitter, #585)',
    'timeline_dose': 'the Timeline tab\'s Dose box (timelineDoseToggled)',
    'burn_estimator_2026_11_28': 'the burn dialog\'s options, with "burn" (burnOptionsChanged)',
    'gid_background_patch': 'nowhere: the preferences file only (gidBackgroundStart reads it)',
    'export_legacy': 'Reflectivity Export, "+ legacy" (setupRefCovarianceBox)',
    'expgui_scan_selector': 'the Experiment layout\'s View > Every scan in Input (expgui.base.set_scan_selector)',
}

GROUP = {g.title: g for g in GROUPS}


def _foil_table(window, d, g, gl):
    """The foils' units, nominal and calibrated thicknesses and run-to-run spread (read-only)."""
    t=QTableWidget(len(absorbers.CAL_FOILS_UM),4,g)
    t.setObjectName('prefFoilTable')
    t.setHorizontalHeaderLabels(['units','nominal um','calibrated um','+/- um'])
    t.setVerticalHeaderLabels(['foil %d' % k for k in range(len(absorbers.CAL_FOILS_UM))])
    tips=['Absorber units of this foil: SPEC #A is the sum of the foils in (binary)',
          '50 um of Al per unit (beamline)',
          'Al-equivalent thickness at 10 keV, fitted to measured joins. Hover a value for its fit error',
          'Run-to-run spread of the foil (leave one run out), used for the error of a ratio: these in '
          'quadrature for the foils that change, plus %.1f %% per step; x%.1f when the overlap is at '
          'Qz >= %.2f 1/A, where single steps scatter more (ABSORBER_RATIOS.md)'
          % (100*absorbers.CAL_STEP_SCATTER,absorbers.CAL_HIGH_QZ_SCALE,absorbers.CAL_HIGH_QZ)]
    for c,tip in enumerate(tips):
        t.horizontalHeaderItem(c).setToolTip(tip)
    for k,(tk,ek,rk) in enumerate(zip(absorbers.CAL_FOILS_UM,absorbers.CAL_FOILS_FIT_ERR_UM,absorbers.CAL_FOILS_RUN_UM)):
        for c,val in enumerate(('%d' % 2**k,'%g' % (absorbers.UNIT_THICKNESS_UM*2**k),'%.1f' % tk,'%.1f' % rk)):
            it=QTableWidgetItem(val)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            it.setTextAlignment(int(Qt.AlignRight | Qt.AlignVCenter))
            if c==2:
                it.setToolTip('%.1f +/- %.1f um (fit); +/- %.1f um run to run' % (tk,ek,rk))
            t.setItem(k,c,it)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setToolTip(absorbers.CAL_PROVENANCE)
    t.resizeColumnsToContents()
    t.setMinimumHeight(t.verticalHeader().length()+t.horizontalHeader().height()+6)
    gl.addWidget(t)
    return t


def _mca_channels(window, d, g, gl):
    """The seven elements in a row, All and Centre under them (gl is the group's grid)."""
    boxes=[]
    sel=window.mcaChannelsPreference()     # the global default, not this file's own selection (#570)
    for k in range(1,8):
        b=WrappingCheckBox(str(k),g)
        b.setObjectName('prefMcaChannel%dCheckBox' % k)
        b.setChecked(not sel or k in sel)
        b.setToolTip('Element %d (#@CHANNEL %d in the MCA file)' % (k,k))
        gl.addWidget(b,0,k-1)
        boxes.append(b)
    allb=QPushButton('All',g)
    allb.setObjectName('prefMcaAllPushButton')
    allb.setToolTip('Sum all elements (EXAFS)')
    gl.addWidget(allb,1,0,1,3)
    centreb=QPushButton('Centre',g)
    centreb.setObjectName('prefMcaCentrePushButton')
    centreb.setToolTip('The central element only, element 1 (XFNTR; owner, 2026-11-19)')
    gl.addWidget(centreb,1,3,1,4)

    def channels_changed(*_):
        chosen=[k for k,b in enumerate(boxes,1) if b.isChecked()]
        window.setPreference('mca_channels',[] if len(chosen) in (0,7) else chosen)

    def all_on():
        for b in boxes:
            b.blockSignals(True)
            b.setChecked(True)
            b.blockSignals(False)
        channels_changed()
    def centre_only():
        for k,b in enumerate(boxes,1):
            b.blockSignals(True)
            b.setChecked(k==1)
            b.blockSignals(False)
        channels_changed()
    for b in boxes:
        b.toggled.connect(channels_changed)
    allb.clicked.connect(all_on)
    centreb.clicked.connect(centre_only)
    d.prefMcaChannelBoxes=boxes


MONITOR_THRESHOLDS = (     # (Settings field, label, tooltip): the thresholds the small dialog sets, in per cent
    ('monc_drop', 'Monc drop', 'A Monc drop: its rate this far below the line through its 5 neighbours each side '
                               '(#559). The step test judges the witness there.'),
    ('ratio_step', 'Monc/Monp step', 'Monc moving against Monp at one point by this much (and 4 times the ratio\'s '
                                     'own scatter): Monc misread, or the beam moved on S1, which the detector tells '
                                     'apart where it can.'),
    ('drift', 'Drift (level 2)', 'The witness this far off a line through its segment (an EXAFS scan\'s side of '
                                 'the edge): Monc and the sample parting slowly. Level 3 uses the strict value.'),
    ('drift_strict', 'Drift (level 3)', 'The drift cut at level 3.'),
    ('beam', 'Beam change (level 2)', 'The beam itself (Monp) changing this much during a point: a dump, a refill. '
                                      'Monc lags and the detector\'s gate is not the scaler\'s, so it does not '
                                      'divide out. Level 3 uses the strict value.'),
    ('beam_strict', 'Beam change (level 3)', 'The beam change at level 3; also the glitch test\'s.'),
    ('spike', 'Detector spike', 'The detector alone jumping this much at one point, Monc and Monc/Monp level.'),
)
MONITOR_TESTS_TIP = {
    'off': 'Monc below 2000 counts/s: the beam was off (the owner, 2026-12-08)',
    'empty': 'the detector recorded nothing where the monitor counted',
    'step': 'a Monc drop the detector did not follow (#559)',
    'ratio': 'Monc moving against Monp at one point',
    'beam': 'the beam itself (Monp) changing during a point',
    'glitch': 'a beam change at the same energy in several scans of a set',
    'spike': 'the detector alone jumping at one point',
    'drop': 'every Monc drop (level 3)',
    'drift': 'the witness drifting off its line (#559)',
    'ratio drift': 'Monc drifting against Monp',
}


def _monitor_doubt(window, d, g, gl):
    """The monitor rule's level, and a button to its tests and thresholds (#601): they write the preference
    'monitor_doubt', the dict lss_core.monitordoubt.Settings reads."""
    from lss_core import monitordoubt as md
    s = md.Settings.from_prefs(window.prefs.get('monitor_doubt') or {})
    lab = QLabel('Level', g)
    combo = QComboBox(g)
    combo.setObjectName('prefMonitorDoubtLevelComboBox')
    for level, name in md.LEVELS.items():
        combo.addItem('%d %s' % (level, name), level)
    combo.setCurrentIndex(max(0, combo.findData(s.level)))
    combo.setToolTip('0 none: nothing left out. 1 steps: the empty and beam-off points, a Monc drop the detector did '
                     'not follow, and Monc against Monp where the detector confirms it (the default, the owner\'s since 2026-12-15). 2 drifts: also '
                     'drifts over 10 %, Monc against Monp unless the detector followed Monc, a beam '
                     'change over 10 % during a point, glitches, detector spikes. 3 strict: also every Monc drop and '
                     'every Monc/Monp flag, drifts over 5 %, beam changes over 2 %.')
    lab.setToolTip(combo.toolTip())
    btn = QPushButton('Tests and thresholds...', g)
    btn.setObjectName('prefMonitorDoubtTestsPushButton')
    btn.setToolTip('Which tests are used, and their thresholds (per cent of the rate or ratio, ln units x 100)')
    gl.addWidget(lab, 0, 0)
    gl.addWidget(combo, 0, 1)
    gl.addWidget(btn, 1, 0, 1, 2)

    def write(**kw):
        cur = md.Settings.from_prefs(window.prefs.get('monitor_doubt') or {}).as_dict()
        cur.update(kw)
        window.setPreference('monitor_doubt', md.Settings.from_prefs(cur).as_dict())
    combo.currentIndexChanged.connect(lambda i: write(level=int(combo.itemData(i))))
    btn.clicked.connect(lambda: _monitor_doubt_dialog(window, d, write))
    d.prefMonitorDoubtLevelComboBox = combo
    d.prefMonitorDoubtTestsPushButton = btn
    return combo


def _monitor_doubt_dialog(window, parent, write):
    """The monitor rule's tests (check boxes) and thresholds (per cent), written on OK."""
    from lss_core import monitordoubt as md
    from PyQt5.QtWidgets import QDialogButtonBox
    s = md.Settings.from_prefs(window.prefs.get('monitor_doubt') or {})
    dlg = QDialog(parent)
    dlg.setObjectName('monitorDoubtDialog')
    dlg.setWindowTitle('Monitor doubt: tests and thresholds')
    lay = QGridLayout(dlg)
    boxes = {}
    for k, t in enumerate(md.TESTS):
        b = QCheckBox(t, dlg)
        b.setObjectName('monitorDoubt_%s_CheckBox' % t.replace(' ', '_'))
        b.setChecked(t in s.tests)
        b.setToolTip(MONITOR_TESTS_TIP.get(t, ''))
        lay.addWidget(b, k // 5, k % 5)
        boxes[t] = b
    spins = {}
    for k, (field, label, tip) in enumerate(MONITOR_THRESHOLDS):
        lab = QLabel(label, dlg)
        sp = QDoubleSpinBox(dlg)
        sp.setObjectName('monitorDoubt_%s_SpinBox' % field)
        sp.setRange(0.1, 100.0)
        sp.setDecimals(1)
        sp.setSingleStep(0.5)
        sp.setSuffix(' %')
        sp.setValue(100.0 * float(getattr(s, field)))
        sp.setToolTip(tip)
        lab.setToolTip(tip)
        lay.addWidget(lab, 2 + k // 2, 2 * (k % 2) + (0 if k % 2 == 0 else 1), 1, 1)
        lay.addWidget(sp, 2 + k // 2, 2 * (k % 2) + 1 + (0 if k % 2 == 0 else 1), 1, 1)
        spins[field] = sp
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dlg)
    lay.addWidget(bb, 3 + len(MONITOR_THRESHOLDS) // 2, 0, 1, 5)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)

    def accept():
        write(tests=[t for t in md.TESTS if boxes[t].isChecked()],
              **{f: spins[f].value() / 100.0 for f, _l, _t in MONITOR_THRESHOLDS})
    dlg.accepted.connect(accept)
    dlg.boxes, dlg.spins = boxes, spins
    parent.monitorDoubtDialog = dlg
    dlg.exec_()
    return dlg


BUILDERS = {'foil_table': _foil_table, 'mca_channels': _mca_channels, 'monitor_doubt': _monitor_doubt}


def _value(window, row):
    """The value a control shows."""
    if row.read:
        return getattr(window, row.read)()
    v = window.prefs.get(row.key, prefs_store.DEFAULTS.get(row.key))
    if row.kind == 'check':
        return bool(v)
    if row.kind == 'spin':
        return float(v)
    if row.kind == 'line':
        return str(v or '')
    return v


def _group(group, d):
    g = QGroupBox(group.title, d)
    if group.name:
        g.setObjectName(group.name)
    if group.tip:
        g.setToolTip(group.tip)
    if group.layout == 'grid':
        return g, QGridLayout(g)
    if group.layout == 'form':
        f = QFormLayout(g)
        f.setRowWrapPolicy(QFormLayout.WrapAllRows)       # label above its field: a column is not as wide
        return g, f
    return g, QVBoxLayout(g)


def _make(window, d, row, g, gl, made):
    """The control of ``row`` in its group ``g`` (layout ``gl``), its value shown; not yet connected."""
    if row.kind == 'custom':
        return BUILDERS[row.build](window, d, g, gl)
    if row.kind == 'label':
        w = QLabel(row.label, g)
        if row.wrap:
            w.setWordWrap(True)
    elif row.kind == 'check':
        w = WrappingCheckBox(row.label, g)               # long sentences wrap instead of widening a column (#479)
        w.setChecked(_value(window, row))
    elif row.kind == 'combo':
        w = QComboBox(g)
        for text, data in row.items:
            w.addItem(text, data)
        w.setCurrentIndex(max(0, w.findData(_value(window, row))))
    elif row.kind == 'spin':
        w = QDoubleSpinBox(g)
        lo, hi, step, decimals, suffix = row.spin
        w.setRange(lo, hi)
        w.setSingleStep(step)
        w.setDecimals(decimals)
        w.setSuffix(suffix)
        w.setValue(_value(window, row))
    else:
        w = QLineEdit(_value(window, row), g)
    if row.name:
        w.setObjectName(row.name)
    if row.tip:
        w.setToolTip(row.tip)
    if row.enabled_by:                                   # before the box's own write: the order of today's lambda
        box = made[row.enabled_by]
        w.setEnabled(box.isChecked())
        box.toggled.connect(w.setEnabled)
    if isinstance(gl, QGridLayout):
        gl.addWidget(w, *row.cell)
    elif isinstance(gl, QFormLayout):
        if row.kind in ('check', 'label') or not row.label:
            gl.addRow(w)
        else:
            gl.addRow(row.label, w)
    else:
        gl.addWidget(w)
    return w


def _connect(window, row, w):
    """A change of ``w`` written through the window (looked up when it fires, so a test's spy sees it)."""
    if row.write == 'setNgui':                           # the window's method itself, as before
        w.toggled.connect(window.setNgui)
        return

    def write(value, key=row.key, how=row.write):
        getattr(window, how)(key, value)
    if row.kind == 'check':
        w.toggled.connect(lambda on: write(bool(on)))
    elif row.kind == 'combo':
        w.currentIndexChanged.connect(lambda i: write(w.itemData(i)))
    elif row.kind == 'spin':
        w.valueChanged.connect(lambda v: write(float(v)))
    elif row.kind == 'line':
        w.editingFinished.connect(lambda: write(str(w.text()).strip()))


def build(window):
    """The Preferences dialog of ``window`` (a MainWindow): GROUPS and ROWS laid out in three columns in a scroll
    area no larger than the screen, each control showing window.prefs, each change written through the window."""
    d = QDialog(window)
    d.setObjectName('preferencesDialog')
    d.setWindowTitle('Preferences')
    # #479 (owner, 2026-12-06: "too tall, make 3 column layout"): three columns of about equal height, Close
    # below them. Column 1: the reduction options (the page that comes first); 2: the reflectivity groups and the
    # detector; 3: reflectivity errors, saving, layout and plotting. Only the places of the groups changed (#597: and the spacing).
    lay=QVBoxLayout(d)
    lay.setContentsMargins(11,6,11,8)
    content=QWidget(d)
    content.setObjectName('prefContent')
    body=QHBoxLayout(content)
    body.setContentsMargins(11,4,11,4)    # #597: the 175 % portrait monitor's fonts made the dialog taller than 1000 px
    scroll=FittingScrollArea(d)        # the guard: a screen smaller than the content scrolls it, never clips
    scroll.setObjectName('prefScrollArea')
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWidget(content)
    lay.addWidget(scroll)
    cols=[]
    for _k in range(3):
        col=QVBoxLayout()
        col.setSpacing(6)
        body.addLayout(col,1)
        cols.append(col)
    boxes, made = {}, {}
    for row in ROWS:
        if row.group not in boxes:                       # a group is made with its first row
            boxes[row.group] = _group(GROUP[row.group], d)
        g, gl = boxes[row.group]
        w = _make(window, d, row, g, gl, made)
        if row.name:
            made[row.name] = w
    for group in GROUPS:
        g, _gl = boxes[group.title]
        cols[group.column].addWidget(g)
        if group.name:
            setattr(d, group.name, g)
    close = QPushButton('Close', d)
    close.setObjectName('prefClosePushButton')
    close.clicked.connect(d.close)
    for col in cols:
        col.addStretch(1)
    lay.addWidget(close)
    for combo in d.findChildren(QComboBox):      # sized to a fixed number of characters, not to the longest item
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(18)
        combo.view().setMinimumWidth(combo.view().sizeHintForColumn(0)+24)
    d.prefContent = content
    avail=QApplication.primaryScreen().availableGeometry()     # never larger than the screen, both ways
    hint=d.sizeHint()
    d.resize(min(hint.width(),avail.width()-30),min(hint.height()+4,avail.height()-60))
    for row in ROWS:
        if row.name and row.kind in ('check', 'combo', 'spin', 'line'):
            _connect(window, row, made[row.name])
    for name, w in made.items():
        setattr(d, name, w)
    d.prefFoilTable = d.findChild(QTableWidget, 'prefFoilTable')
    d.prefClosePushButton = close
    return d


def _badges(window, value):
    window.updateBadges()


def _low_background(window, value):
    if hasattr(window, 'errorFields'):              # #448: the error model takes it at once
        window.setErrorModel()


def _mca_fit_mode(window, value):
    window.applyMcaFitMode()


def _pilatus_reading(window, value):
    images.FLAT_FIELD_EXACT = not value
    ew = getattr(window, 'experimentLayoutsWindow', None)     # its raw frame on the screen: read again now
    raw = getattr(ew, 'pages', {}).get(('reflectivity', 'raw')) if ew is not None else None
    if raw is not None:
        raw.reading_changed()


def _worker_processes(window, value):              # #424: started in the background, or stopped
    from lss_core import procpool
    if value:
        procpool.start(on_ready=lambda state: window.log.info('worker processes: %s', procpool.describe()))
    else:
        procpool.stop()


def _burn_legacy_tab(window, value):
    if getattr(window, 'uipdburn', None) is not None:
        tabs = getattr(window.uipdburn, 'burnTabWidget', None)
        if tabs is not None:
            tabs.setTabVisible(1, bool(value))


def _calibrated_foils(window, value):
    if not value and isinstance(window.absfac, absorbers.Foils):
        window.ui.AbsFacLineEdit.setText(str(absorbers.factor_at(window.absfac.energy_kev)[0]))
    window.notify('Absorbers: ' + ('calibrated foils where they apply' if value else '50 um Al per unit'),
                  title='Absorbers', level='info')
    window.absFacFromEnergy()


def _mca_channels_changed(window, value):
    own = bool(window.prefs.get('mca_elements', False)) and getattr(window, 'mcaElementsChosen', None) is not None
    window.notify('Fluorescence detector: ' + ('all elements summed' if not value else
                                                'element(s) %s' % ', '.join(map(str, value))) +
                  (' (the default; this file keeps its own selection)' if own else ''),
                  title='Fluorescence detector', level='info')
    scans = getattr(window, 'selectedScanNums', None) or []
    if scans and window.specPar.get(scans[0], {}).get('Detector') == 'Vortex' and getattr(window, 'mcafhead', None):
        window.forgetImageSelection()
        window.ui.imageListWidget.blockSignals(True)
        window.ui.imageListWidget.clear()       # rebuilt with the new elements (the list builder appends)
        window.ui.imageListWidget.blockSignals(False)
        window.updateMcaImageList()


def _mca_elements_changed(window, value):
    window.notify('Fluorescence detector: per-element fits ' + ("on (the fit code's method)" if value else 'off'),
                  title='Fluorescence detector', level='info')
    window.mcaElementsPreferenceChanged()


def _plot_line_weight(window, value):
    window.applyPlotWeight()
    window.redrawDataPlots()


# what the window does at once when a preference changes, for the dialog and every other caller alike
BEFORE_SAVE = {'ref_patch_method': _badges, 'state_badges': _badges, 'ref_low_background': _low_background,
               'mca_fit_legacy': _mca_fit_mode, 'pilatus_ff_legacy': _pilatus_reading,
               'worker_processes': _worker_processes, 'burn_legacy_tab': _burn_legacy_tab}
AFTER_SAVE = {'calibrated_foils': _calibrated_foils, 'mca_channels': _mca_channels_changed,
              'mca_elements': _mca_elements_changed, 'plot_line_weight': _plot_line_weight}


def set_preference(window, key, value):
    """MainWindow.setPreference (#465 plan 3): keep ``value`` in window.prefs, act on it (BEFORE_SAVE), write the
    preferences file (a failure is said once a session), then act on what needs the file (AFTER_SAVE). An unchanged
    value does nothing."""
    if window.prefs.get(key) == value:
        return
    window.prefs[key] = value
    if key in BEFORE_SAVE:
        BEFORE_SAVE[key](window, value)
    err = prefs_store.save(window.prefs)
    if err and not getattr(window, 'prefsSaveNoted', False):
        window.prefsSaveNoted = True
        window.notify('Preferences could not be saved (%s); they hold for this session.' % err, title='Preferences')
    if key in AFTER_SAVE:
        AFTER_SAVE[key](window, value)
