"""File > Preferences, built from one table (#465 plan 3; spec C2).

GROUPS and ROWS are the dialog: a new option is one Row, and one entry in set_preference's BEFORE_SAVE or
AFTER_SAVE if the window must act on it at once. Its key goes in lss_core.preferences.DEFAULTS (or
OPTIONAL), or it is not kept at a restart (tests/test_preferences_kept.py); a preference set elsewhere in the window
goes in NOT_IN_DIALOG (tests/test_prefsdialog.py). Two tests change with a new option, deliberately: its key joins
the stored dict of tests/test_gui_preferences.py::test_settings_are_saved_and_read_back, and the dialog's
fingerprint is rewritten (LSS_UPDATE_PREFS_DIALOG=1, tests/test_gui_preferences_table.py), or that test fails.

ROWS are in the order the controls are made, which is the dialog's tab order: column 2's groups, then column 3's,
then column 1's Reduction options (#479 moved the groups, not the order). Short labels and short tooltips; a
row's explanation is its entry in the manual's Addendum (``entry``, rule 9).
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
from views import addendumtip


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
    tip: str = ''        # the short tooltip (rule 9: one sentence or less)
    entry: str = ''      # its key in the manual's Addendum, where the explanation is (views.addendumtip.tip)


@dataclass(frozen=True)
class Row:
    key: str             # the preference the control writes ('' for a label)
    kind: str            # 'check', 'combo', 'spin', 'line', 'label' or 'custom'
    group: str           # its Group's title
    label: str = ''      # a check box's or a label's text; in a form, the label of a combo, spin or line row
    tip: str = ''        # the short tooltip (rule 9: one sentence or less)
    entry: str = ''      # its key in the manual's Addendum, where the explanation is (views.addendumtip.tip)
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
    Group('Saving', 2, 'vbox',
          tip='Where the Save buttons put results: the SPEC file\'s workbook.', entry='prefs.saving'),
    # F25, #148: the owner the .ort files name (owner, 2026-11-27)
    Group('ORSO header', 2, 'form',
          tip='The owner and affiliation the ORSO files (.ort) name in their header.', entry='prefs.orso-header'),
    Group('Layout', 2, 'form'),              # a form since Starts in (the flip, 2026-12-24): its combo has a label
    # #415 (owner, 2026-12-03: "We can display data faster and less accurate and save data and figures using
    # the accurate processing"): the maps' resampling on screen and in saved figures
    Group('Plotting', 2, 'form', name='prefPlottingGroup'),
    Group('Reduction options', 0, 'form', name='prefReductionGroup',
          tip='Which path an action takes where the program has a legacy one and a new one.',
          entry='prefs.reduction-options'),
    # #601 (owner, 2026-12-12: "level 2 as default, with global preference settable (thresholds, thresholds used)";
    # level 1 the default since 2026-12-15, the owner's menu)
    Group('Monitor doubt', 0, 'grid', name='prefMonitorDoubtGroup',
          tip='The rule that leaves out points where the monitor or the detector misbehaved.',
          entry='prefs.monitor-doubt'),
)

ROWS = (
    Row('calibrated_foils', 'check', 'Absorber foils', 'Calibrated foils', name='prefCalibratedCheckBox',
        tip='Use the measured foil thicknesses instead of 50 um Al per unit, where "from E" applies them.',
        entry='prefs.calibrated-foils'),
    Row('', 'custom', 'Absorber foils', build='foil_table'),
    Row('', 'label', 'Absorber foils', '%.2f-%.2f keV' % absorbers.CAL_RANGE_KEV, name='prefFoilRangeLabel',
        tip='The energies where the calibrated foils are used.', entry='prefs.foil-range'),
    Row('patch_auto_known_ratio', 'check', 'Ref Patch', 'Known ratio when fit error >', name='prefPatchAutoCheckBox',
        cell=(0, 0),
        tip='At a join, use the calibrated foils\' ratio instead of the fitted factor when the fit is too uncertain.',
        entry='prefs.patch-auto'),
    Row('patch_threshold_percent', 'spin', 'Ref Patch', name='prefPatchThresholdSpinBox',
        spin=(0.1, 100.0, 0.5, 1, ' %'), cell=(0, 1), enabled_by='prefPatchAutoCheckBox',
        tip='Relative error of the fitted patch factor above which the known ratio is used'),
    Row('patch_foil_prior', 'check', 'Ref Patch', 'Foil prior', name='prefPatchFoilPriorCheckBox', cell=(1, 0),
        tip='Joint fit: combine each join\'s fitted factor with the calibrated foils\' ratio, weighted by their errors.',
        entry='prefs.patch-foil-prior'),
    Row('patch_between_scans', 'check', 'Ref Patch', 'Between-scan error', name='prefPatchBetweenScansCheckBox',
        cell=(2, 0, 1, 2),
        tip='Joint fit: add to each join\'s error the step between two scans that the overlap fit cannot see.',
        entry='prefs.patch-between-scans'),
    # the Reduction options' two combos are made here, as before #479 moved them (Q-UI-B4): the tab order
    Row('ref_patch_method', 'combo', 'Reduction options', 'Reflectivity patch', name='prefPatchMethodComboBox',
        items=(('Joint fit', 'joint'), ('Legacy fit', 'legacy')), read='refPatchMethod',
        tip='How the scale factor at a join is fitted: the joint fit, or the legacy fit.',
        entry='prefs.patch-method'),
    Row('ref_patch_output', 'combo', 'Reduction options', 'Reflectivity output', name='prefPatchOutputComboBox',
        items=(('Stitched', 'stitched'), ('Every point', 'points'), ('Averaged chain (legacy)', 'averaged')),
        read='refPatchOutput',
        tip='The curve Ref Patch gives: stitched, every point, or the averaged chain.',
        entry='prefs.patch-output'),
    Row('', 'label', 'Reflectivity errors', 'One count more per box below', wrap=True),
    Row('ref_low_background', 'spin', 'Reflectivity errors', name='prefLowBackgroundSpinBox',
        spin=(0.0, 100.0, 0.5, 1, ' background counts per box'), read='lowBackground',
        tip='Below this mean background count per box, a reflectivity point\'s error gets one count more in each box.',
        entry='prefs.low-background'),
    Row('save_asks_note', 'check', 'Saving', 'Ask for a note on every Save', name='prefSaveNoteCheckBox',
        tip='Whether every Save asks for a short note, kept with that version in the workbook.',
        entry='prefs.save-note'),
    Row('auto_save', 'check', 'Saving', 'Save every reduction automatically', name='prefAutoSaveCheckBox',
        tip='Save each finished reduction into the workbook without asking.', entry='prefs.auto-save'),
    Row('restore_workbook_settings', 'check', 'Saving', 'Restore a file\'s settings when it is opened',
        name='prefRestoreSettingsCheckBox',
        tip='Opening a SPEC file applies the settings its workbook recorded at the last save.',
        entry='prefs.restore-settings'),
    Row('orso_owner_name', 'line', 'ORSO header', 'Name', name='prefOrsoNameLineEdit',
        tip='Written as the owner\'s name in the ORSO header of every .ort file.'),
    Row('orso_owner_affiliation', 'line', 'ORSO header', 'Affiliation', name='prefOrsoAffiliationLineEdit',
        tip='Written as the owner\'s affiliation in the ORSO header of every .ort file.'),
    # the flip (the owner, 2026-12-23; 2026-12-24): the window a start opens; read at the start only
    Row('start_window', 'combo', 'Layout', 'Starts in', name='prefStartWindowComboBox',
        items=(('Experiment layout', 'layout'), ('The old GUI', 'old')),
        tip='The window the reader opens at start; the other one is in the View menu.', entry='prefs.start-window'),
    Row('ngui', 'check', 'Layout', 'ngui (new layout, prototype)', name='prefNguiCheckBox', write='setNgui',
        tip='Opens a second window with a non-functional sketch of a proposed new layout.', entry='prefs.ngui'),
    Row('state_badges', 'combo', 'Layout', name='prefBadgesComboBox',
        items=(('State badges: on', 'on'), ('State badges: when not default', 'when_not_default'),
               ('State badges: off', 'off')),
        tip='Whether the badges at the right of the status bar show always, only when changed, or never.',
        entry='prefs.state-badges'),
    Row('map_display', 'combo', 'Plotting', 'Maps on screen', name='prefMapDisplayComboBox',
        items=(('Fast (pixels as they are)', 'fast'), ('Smooth (bicubic)', 'smooth')), write='setMapPreference',
        tip='How the GID map and the GISAXS view are resampled onto the screen.', entry='prefs.map-display'),
    Row('map_export', 'combo', 'Plotting', 'Maps in saved figures', name='prefMapExportComboBox',
        items=(('Smooth (bicubic)', 'smooth'), ('Pixels as they are', 'fast'),
               ('As on screen', display.MAP_EXPORT_AS_SHOWN)), write='setMapPreference',
        tip='How the GID map and the GISAXS view are resampled in a saved figure.', entry='prefs.map-export'),
    Row('plot_line_weight', 'combo', 'Plotting', 'Line weight', name='prefPlotLineWeightComboBox',
        items=(('Thin (1.6)', '1.6'), ('Medium (2.0, default)', '2.0'), ('Heavy (2.5)', '2.5'),
               ('Heavier (3.0)', '3.0')),
        tip='How heavy the lines of the 1D plots are, on screen and in saved figures.', entry='prefs.line-weight'),
    Row('sum_all_legacy_average', 'check', 'Reduction options', 'Sum All: average of normalised frames (legacy)',
        name='prefSumAllLegacyCheckBox',
        tip='Sum All as the mean of the frames each normalised alone, as before, instead of one pooled sum.',
        entry='prefs.sum-all-legacy'),
    Row('repeats_legacy_average', 'check', 'Reduction options', 'Ref Patch repeats: average (legacy)',
        name='prefRepeatsLegacyCheckBox',
        tip='Merge repeated reflectivity scans as an equal-weight mean, as before.', entry='prefs.repeats-legacy'),
    Row('gisaxs_raw_counts', 'check', 'Reduction options', 'GISAXS: raw counts (legacy)',
        name='prefGisaxsRawCheckBox',
        tip='Sum GISAXS frames as raw counts, as before, instead of per Monc.', entry='prefs.gisaxs-raw'),
    Row('pilatus_ff_legacy', 'check', 'Reduction options', 'PILATUS3: as camserver stored, sqrt errors (legacy)',
        name='prefPilatusFfLegacyCheckBox',
        tip='Read PILATUS3 frames as camserver stored them, with sqrt errors, as before.',
        entry='prefs.pilatus-ff-legacy'),
    Row('ref_keep_saturated', 'check', 'Reduction options', 'Ref Patch: keep points with saturated pixels',
        name='prefRefKeepSaturatedCheckBox',
        tip='Keep reflectivity points whose boxes hold a saturated pixel, as before, instead of leaving them out.',
        entry='prefs.ref-keep-saturated'),
    Row('burn_legacy_tab', 'check', 'Reduction options', 'Burn test: show the Legacy tab',
        name='prefBurnLegacyCheckBox',
        tip='Also show the burn dialog\'s Legacy tab, the original plots.', entry='prefs.burn-legacy-tab'),
    Row('worker_processes', 'check', 'Reduction options', 'Fits on worker processes',
        name='prefWorkerProcessesCheckBox',
        tip='Run many small fits on worker processes that start in the background.',
        entry='prefs.worker-processes'),
    Row('monitor_doubt', 'custom', 'Monitor doubt', build='monitor_doubt',
        tip='The monitor rule (#601): its level, tests and thresholds, kept as the preference monitor_doubt. Every '
            'reduction of the window and the Experiment layout takes it (Ref Patch, Fit lines and Sum All, GID '
            'Patch, burn tests, EXAFS; not the legacy patch) and writes it into its recipe, so a remake leaves out '
            'the same points; which points were left out, and why, is said in Messages (#621)'),
)

# the preferences the window sets elsewhere: key -> where (tests/test_prefsdialog.py)
NOT_IN_DIALOG = {
    'ref_qoff_method': 'Reflectivity tab, how Qoff is set by itself (refQoffModeChanged)',
    'rrf_resolution': "Reflectivity tab, 'R_F with resolution' (refRrfResolutionToggled)",
    'live_on_open': 'the Live box (setupLive)',
    'peak_fit': 'the line cuts\' Fit options dialog (buildCutFitDialog)',
    'mca_fit': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged and mcaPresetApply)',
    'export_orso': 'Reflectivity Export, "+ ORSO" (setupRefCovarianceBox)',
    'live_interval_s': 'nowhere: the default, read by the live updates',
    'burn': 'the burn dialog\'s options (burnOptionsChanged)',
    'select_whole_series': 'the scan list\'s whole-series box (setupSeriesBox)',
    'mca_line_options': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged and mcaPresetApply)',
    'panes_shown': 'the View menu\'s panes (rememberPane)',
    'pil_display': 'the Pilatus frames display (pilSaveDisplay)',
    'fit_residuals': 'the residual panels (setFitResiduals)',
    'plot_options': 'each tab\'s Plot options (setPlotOptions)',
    'export_folder': 'Reflectivity Export\'s folder (saveRefData)',
    'export_all_formats': 'File > Export all (exportAllRun); the Experiment layout\'s File > Export… (export_run)',
    'mca_range': 'the MCA tab\'s Range field (keepMcaRange)',
    'mca_split': 'the MCA tab\'s splitter (setupMcaLayout)',
    'splitter_sizes': 'the tabs\' other splitters, dragged (keepSplitter, #585)',
    'timeline_dose': 'the Timeline tab\'s Dose box (timelineDoseToggled)',
    'burn_estimator_2026_11_28': 'the burn dialog\'s options, with "burn" (burnOptionsChanged)',
    'gid_background_patch': 'nowhere: the preferences file only (gidBackgroundStart reads it)',
    'export_legacy': 'Reflectivity Export, "+ legacy" (setupRefCovarianceBox)',
    'expgui_series_selector': 'the Experiment layout\'s Data dock, Series selector (new) (series_selector_toggled)',
    # #738 Task 5b (the owner's spec of 2026-12-17: every preference that changes an MCA fit moves into the Fit
    # setup sub-tab): kept as preferences, written by the sub-tab and the Data strip; their BEFORE_SAVE and
    # AFTER_SAVE effects stay
    'mca_elements': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged, Checks and output: Per-element fits)',
    'mca_fit_data_weights': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged, Statistics: Weights)',
    'mca_fit_recommended': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged, Statistics: Method from the conditions)',
    'mca_pymca_beside': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged, Preset: PyMca beside)',
    'mca_pymca_each': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged, Preset: PyMca beside, each)',
    'mca_fit_legacy': 'the MCA tab\'s Fit setup sub-tab (views/fitsetup.py, through mcaFitSetupChanged, Preset: Legacy Fit dialog)',
    'mca_channels': 'the MCA tab\'s Data strip, its element ticks with the per-element fits off (mcaElementsBoxChanged), and its Fit setup sub-tab\'s Checks and output: Default for new files (mcaDefaultElementsChosen, m01 a2)',
}

GROUP = {g.title: g for g in GROUPS}


def setting_names():
    """The preferences the dialog shows, by key (#738 Task 5b: the MCA fit's moved to the Fit setup sub-tab)."""
    return {r.key for r in ROWS if r.key}


def _foil_table(window, d, g, gl):
    """The foils' units, nominal and calibrated thicknesses and run-to-run spread (read-only)."""
    t=QTableWidget(len(absorbers.CAL_FOILS_UM),4,g)
    t.setObjectName('prefFoilTable')
    t.setHorizontalHeaderLabels(['units','nominal um','calibrated um','+/- um'])
    t.setVerticalHeaderLabels(['foil %d' % k for k in range(len(absorbers.CAL_FOILS_UM))])
    tips=['Absorber units of this foil: SPEC #A is the sum of the foils in (binary)',
          '50 um of Al per unit (beamline)',
          'Al-equivalent thickness at 10 keV, fitted to measured joins. Hover a value for its fit error',
          addendumtip.text('Run-to-run spread of the foil (leave one run out), used for the error of a ratio.',
                           'prefs.foil-table')]      # how it combines, with its constants: the entry (#719)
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
    addendumtip.tip(t, 'The calibrated foils: units, nominal and calibrated thickness, and run-to-run spread.',
                    'prefs.foil-table')
    t.resizeColumnsToContents()
    t.setMinimumHeight(t.verticalHeader().length()+t.horizontalHeader().height()+6)
    # every column whole (2026-12-24: "calibrated um" was cut to "54." behind a horizontal scroll bar): the group grows
    # to the table's width, with room for a vertical scroll bar where the dialog is short
    t.setMinimumWidth(t.verticalHeader().sizeHint().width()+t.horizontalHeader().length()+2*t.frameWidth()
                      +t.verticalScrollBar().sizeHint().width()+2)
    gl.addWidget(t)
    return t


MONITOR_THRESHOLDS = (     # (Settings field, label, short tooltip, Addendum key or ''): the thresholds the small
    #                        dialog sets, in per cent
    ('monc_drop', 'Monc drop', 'A Monc point this far below the line through its neighbours counts as a drop.',
     'prefs.monitor-monc-drop'),
    ('ratio_step', 'Monc/Monp step', 'Monc moving against Monp at one point by this much counts as a step.',
     'prefs.monitor-ratio-step'),
    ('drift', 'Drift (level 2)', 'The witness this far off a line through its segment counts as drift.',
     'prefs.monitor-drift'),
    ('drift_strict', 'Drift (level 3)', 'The drift cut at level 3.', ''),
    ('beam', 'Beam change (level 2)', 'The beam (Monp) changing this much during a point counts as a beam change.',
     'prefs.monitor-beam'),
    ('beam_strict', 'Beam change (level 3)', 'The beam change at level 3; also the glitch test\'s.', ''),
    ('spike', 'Detector spike', 'The detector alone jumping this much at one point, Monc and Monc/Monp level.', ''),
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
    level_tip = 'Monitor doubt level: 0 off, 1 flags steps, 2 also drifts, 3 strict.'
    addendumtip.tip(combo, level_tip, 'prefs.monitor-doubt-level')
    addendumtip.tip(lab, level_tip, 'prefs.monitor-doubt-level')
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
    for k, (field, label, tip, entry) in enumerate(MONITOR_THRESHOLDS):
        lab = QLabel(label, dlg)
        sp = QDoubleSpinBox(dlg)
        sp.setObjectName('monitorDoubt_%s_SpinBox' % field)
        sp.setRange(0.1, 100.0)
        sp.setDecimals(1)
        sp.setSingleStep(0.5)
        sp.setSuffix(' %')
        sp.setValue(100.0 * float(getattr(s, field)))
        for w in (sp, lab):
            if entry:
                addendumtip.tip(w, tip, entry)
            else:
                w.setToolTip(tip)
        lay.addWidget(lab, 2 + k // 2, 2 * (k % 2) + (0 if k % 2 == 0 else 1), 1, 1)
        lay.addWidget(sp, 2 + k // 2, 2 * (k % 2) + 1 + (0 if k % 2 == 0 else 1), 1, 1)
        spins[field] = sp
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dlg)
    lay.addWidget(bb, 3 + len(MONITOR_THRESHOLDS) // 2, 0, 1, 5)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)

    def accept():
        write(tests=[t for t in md.TESTS if boxes[t].isChecked()],
              **{f: spins[f].value() / 100.0 for f, _l, _t, _e in MONITOR_THRESHOLDS})
    dlg.accepted.connect(accept)
    dlg.boxes, dlg.spins = boxes, spins
    parent.monitorDoubtDialog = dlg
    dlg.exec_()
    return dlg


BUILDERS = {'foil_table': _foil_table, 'monitor_doubt': _monitor_doubt}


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


def _tip(widget, short, entry):
    """The short tooltip, with the pointer to its Addendum entry where it has one (rule 9)."""
    if entry:
        addendumtip.tip(widget, short, entry)
    else:
        widget.setToolTip(short)


def _group(group, d):
    g = QGroupBox(group.title, d)
    if group.name:
        g.setObjectName(group.name)
    if group.tip:
        _tip(g, group.tip, group.entry)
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
        _tip(w, row.tip, row.entry)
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


def _with_clause(short, clause):
    """``short`` with ``clause`` (it starts with '; ') added to its one sentence."""
    return short.rstrip().rstrip('.') + clause + '.'


def _layout_rows(made, greyed, notes):
    """The Experiment layout's use of the dialog (the Preferences gap, 2026-12-24): each row of ``greyed`` (its key,
    or its objectName for a row with no key -> clause) disabled, with its label, and its tooltip given the clause;
    each row of ``notes`` keeps its control and gains its clause."""
    for row in ROWS:
        ident = row.key or row.name
        clause = greyed.get(ident) or notes.get(ident)
        if not (clause and row.name and row.name in made):
            continue
        w = made[row.name]
        _tip(w, _with_clause(row.tip, clause), row.entry)
        if ident not in greyed:
            continue
        if row.enabled_by:                               # its box no longer enables it
            made[row.enabled_by].toggled.disconnect(w.setEnabled)
        w.setEnabled(False)
        lay = w.parentWidget().layout()
        label = lay.labelForField(w) if isinstance(lay, QFormLayout) else None
        if label is not None:
            label.setEnabled(False)


def build(window, greyed=None, notes=None, parent=None):
    """The Preferences dialog of ``window`` (a MainWindow): GROUPS and ROWS laid out in three columns in a scroll
    area no larger than the screen, each control showing window.prefs, each change written through the window.

    The Experiment layout (the Preferences gap, 2026-12-24) passes a stand-in for ``window`` (expgui.prefs.LayoutPrefs),
    its own window as ``parent``, ``greyed`` (key -> a clause for the tooltip: the row is disabled) and ``notes`` (key
    -> a clause for the tooltip). With none of them, the old window's dialog is as before."""
    d = QDialog(window if parent is None else parent)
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
    if greyed or notes:
        _layout_rows(made, greyed or {}, notes or {})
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
    pages = getattr(ew, 'pages', {}) if ew is not None else {}
    raw = pages.get(('reflectivity', 'raw'))
    if raw is not None:
        raw.reading_changed()
    for exp in ('gid', 'gixos', 'gisaxs'):                     # #947: their keys hold the reading; sync reads again
        page = pages.get((exp, 'raw'))
        if page is not None and hasattr(page, 'sync'):
            page.sync()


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
    on = bool(window.prefs.get('mca_elements', False))
    own = on and getattr(window, 'mcaElementsChosen', None) is not None
    # m01 a2: or the file holds the default it opened with (Fit setup's "Default for new files" ticked)
    held = on and not own and getattr(window, 'mcaElementsDefaultAtOpen', None) is not None
    window.notify('Fluorescence detector: ' + ('all elements summed' if not value else
                                                'element(s) %s' % ', '.join(map(str, value))) +
                  (' (the default; this file keeps its own selection)' if own else
                   ' (the default for files opened later)' if held else ''),
                  title='Fluorescence detector', level='info')
    tab = getattr(window, 'mcaFitSetup', None)
    if tab is not None:                      # m01 a2: Fit setup's "Default for new files" shows it, set from anywhere
        tab.set_default_elements(window.mcaChannelsPreference())
    if own or held:
        return                           # the file's sum does not follow the default: nothing to sum or draw again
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
    if key in getattr(window, 'MCA_FIT_SETUP_KEYS', ()):     # #738: the Fit setup sub-tab shows it, wherever it was set
        refresh = getattr(window, 'mcaFitSetupRefresh', None)
        if refresh is not None:
            refresh()
