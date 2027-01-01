# Parity: the old window and the Experiment layout (generated; do not edit)

Made by `tests/tools/parity_table.py` from `expgui/parity.py` and `docs/gui/inventory/*.yaml`. The owner decided on 2026-12-23 that the Experiment layout becomes the default window once everything the old window does is hosted in it. Each control of the old window has one row here.

- **hosted:** the layout does its job; the layout widgets that do it are named (a control may be hosted in more than one place while the two windows overlap).
- **gap:** the layout lacks it yet; the gap says which piece of work brings it in.
- **to File › Export…:** it writes to a file, and File › Export… does not do it yet; all write-outs move to that one top-level menu (one it does is hosted by `expExportAction`).
- **old GUI only:** it only means something in the old window.

`tests/test_expgui_parity.py` fails when a control has no row, when a hosted widget is gone, and when a write-out sits on a layout page that is not on the pending list.

## Count

| status | controls |
|---|---|
| hosted | 309 |
| gap | 305 |
| to File › Export… | 8 |
| old GUI only | 6 |
| all | 628 |

## Gaps

| gap | controls | what it lacks |
|---|---|---|
| patching | 7 | #882: Reflectivity's Patching tab, first in the tab order, with the join dialog as a join-by-join process (a prototype first) |
| prefs-follow | 11 | preferences the Experiment layout shows greyed: it does not follow them yet, or they mean something only in the old GUI |
| write-access | 3 | giving up or asking for the workbook's write access, and its read-only light |
| live | 1 | Live: watching the SPEC file for new scans (the layout reloads by hand) |
| plot-options | 96 | the plot options, scale and limits dialogs and the per-plot style ticks; the consistency table (#679 idea 1) says which plot type gets which |
| movie | 1 | the frame movie's loop tick |
| peak-fit | 20 | the peak fit panel, its limits and its options |
| mca-fit-options | 40 | the fluorescence line-fit options as settings: line width, noise, escapes, pile-up, presets |
| mca-elements | 22 | choosing the MCA detector elements, and the Elements, Sum, Combined and Ratio views |
| mca-input | 5 | typed or file energy calibration, and the monitor MCA spectra are divided by |
| mca-integral | 7 | the MCA integral rows: edit, delete, and merge rows by an x window |
| mca-check | 2 | the Fit check's Play button and its partner window |
| burn | 36 | the old burn-test dock's controls that the Dynamics pages lack |
| frames | 9 | the old left panel's frame list under the scan list (frames with S#, F#, Qz; Select All, Sum All, outlier rejection) and its background list (scale factor, ignore negative, removing single frames) |
| files | 20 | plain text files from disk: the old Plot and 2D_Plot tabs (Session, Files in the layout plan) |
| scan-plot | 5 | the old SpecPlot extras: a second y column, per second, point numbers, Save into the workbook |
| roi-manual | 10 | hand analysis of one Qz point: Analyze, Accept, a typed ROI centre, the search window, comments, the point lists |
| bad-pixels | 2 | the typed ROI bad-pixel factor, and the list of corrected pixels |
| subphase | 1 | the old Reflectivity bottom row: the subphase menu that sets Qc |
| absorber-ratio | 2 | the typed absorber ratio and its from-energy tick of the old left panel |
| scan-details | 3 | the Scan Details dialog |
| align-typed-centres | 2 | typed instead of fitted centres in the g_l2 and g_l3 calculations |

No write-out button is left on a layout page: File › Export… writes them all (gap 4b).


## compare

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `compareTab` | Compare | Main window tabs, just left of Timeline | hosted | `compareTab` — Reflectivity > Compare embeds the old Compare tab |
| `compareListWidget` | R0003 v2  S# 6–9 | Compare > left | hosted | `compareListWidget` — the curve list of Reflectivity > Compare |
| `comparePlotWidget` |  | Compare > right | hosted | `comparePlotWidget` — the plot of Reflectivity > Compare |
| `compareOrderComboBox` | Order by: series \| time saved \| sx | Compare > top | hosted | `compareOrderComboBox` — the order box of Reflectivity > Compare |
| `compareRatioCheckBox` | Ratio to the first | Compare > top | hosted | `compareRatioCheckBox` — the ratio tick of Reflectivity > Compare |
| `compareRrfCheckBox` | R/R_F | Compare > top | hosted | `compareRrfCheckBox` — the R/R_F tick of Reflectivity > Compare |
| `compareFollowCheckBox` | Follow new | Compare > top | hosted | `compareFollowCheckBox` — the follow-new tick of Reflectivity > Compare |
| `compareInfoLabel` | 2 saved R curves in 20260923_reader.xlsx | Compare > top | hosted | `compareInfoLabel` — the info line of Reflectivity > Compare |

## cuts

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `cutAreaTab` | Line/Area Cuts | Line/Area Cuts | hosted | `cutAreaTabBody`, `gidClassicCutsTab` — GID › Map & cuts (classic) › Cuts: the old Line/Area Cuts page, moved in whole |
| `cutOffsetCheckBox` | Offset Factor: | Line/Area Cuts | hosted | `cutOffsetCheckBox` — GID › Map & cuts (classic) › Cuts: the old one, moved in with its page |
| `cutOffsetLineEdit` | 1.0 | Line/Area Cuts | hosted | `cutOffsetLineEdit` — GID › Map & cuts (classic) › Cuts: the old one, moved in with its page |
| `cutErrorbarCheckBox` | Errorbar | Line/Area Cuts | hosted | `cutErrorbarCheckBox` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutClearGraphPushButton` | Clear Graph | Line/Area Cuts | hosted | `cutClearGraphPushButton` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutExportPushButton` | Export | Line/Area Cuts | hosted | `expExportAction` — File › Export… writes the cuts on show of GID, GIXOS and GISAXS Reduce & fit, and saved line cuts as columns (.txt) |
| `cutSaveWorkbookPushButton` | Save | Line/Area Cuts | hosted | `cutSaveWorkbookPushButton` — GID › Map & cuts (classic) › Cuts: the old one, moved in with its page (Save result in the left column) |
| `cutPlotMplWidget` |  | Line/Area Cuts | hosted | `cutPlotMplWidget` — GID › Map & cuts (classic) › Cuts: the old one, moved in with its page |
| `cutLogXCheckBox` | LogX | Line/Area Cuts | hosted | `cutLogXCheckBox` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutLogYCheckBox` | LogY | Line/Area Cuts | hosted | `cutLogYCheckBox` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutGridCheckBox` | Grid | Line/Area Cuts | hosted | `cutGridCheckBox` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutLegendCheckBox` | Legend | Line/Area Cuts | hosted | `cutLegendCheckBox` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutLegendLocComboBox` |  | Line/Area Cuts | hosted | `cutLegendLocComboBox` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutFitPushButton` | Fit peaks | Line/Area Cuts | hosted | `cutFitPushButton` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |
| `cutFitOptionsPushButton` | Fit options... | Line/Area Cuts | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts carries the old one; the other pages still lack it |

## dialogs

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `preferencesDialog` | Preferences | Preferences | hosted | `expPreferencesAction` — File › Preferences… opens the same dialog on the shared preferences |
| `prefCalibratedCheckBox` | Calibrated foils | Preferences > Absorber foils | hosted | `absorbersCalibratedFoilsCheckBox` — Absorbers › Foils: Calibrated foils where known, the layout's own setting (#961 batch C); the row stays greyed in the layout's Preferences |
| `prefFoilTable` |  | Preferences > Absorber foils | hosted | `expPreferencesAction` — the foil table of File › Preferences…, read-only as in the old GUI |
| `prefFoilRangeLabel` | 9.70-10.30 keV | Preferences > Absorber foils | hosted | `absorbersCalibratedFoilsLabel` — Absorbers › Foils says where the calibrated foils are known; the row stays greyed in the layout's Preferences |
| `prefPatchAutoCheckBox` | Known ratio when fit error > | Preferences > Ref Patch | gap | prefs-follow — greyed: the layout's patch never switches to the known ratio by itself |
| `prefPatchThresholdSpinBox` | 3.0 % | Preferences > Ref Patch | gap | prefs-follow — greyed: the layout's patch never switches to the known ratio by itself |
| `prefPatchMethodComboBox` |  | Preferences > Reduction options (moved from Ref Patch, 2026-11-23, F86) | hosted | `reflMethodComboBox`, `expPreferencesAction` — Patch method combo of Reflectivity > Patching; File › Preferences… sets it for each file opened |
| `prefMcaChannel1CheckBox` | 1 | Preferences > Fluorescence detector | gap | mca-elements — no choice of detector elements |
| `prefMcaChannel2CheckBox` | 2 | Preferences > Fluorescence detector | gap | mca-elements — no choice of detector elements |
| `prefMcaChannel3CheckBox` | 3 | Preferences > Fluorescence detector | gap | mca-elements — no choice of detector elements |
| `prefMcaChannel4CheckBox` | 4 | Preferences > Fluorescence detector | gap | mca-elements — no choice of detector elements |
| `prefMcaChannel5CheckBox` | 5 | Preferences > Fluorescence detector | gap | mca-elements — no choice of detector elements |
| `prefMcaChannel6CheckBox` | 6 | Preferences > Fluorescence detector | gap | mca-elements — no choice of detector elements |
| `prefMcaChannel7CheckBox` | 7 | Preferences > Fluorescence detector | gap | mca-elements — no choice of detector elements |
| `prefMcaAllPushButton` | All | Preferences > Fluorescence detector | gap | mca-elements — no All elements button |
| `prefMcaCentrePushButton` | Centre | Preferences > Fluorescence detector | gap | mca-elements — no Centre element button |
| `prefSaveNoteCheckBox` | Ask for a note on every Save | Preferences > Saving | gap | prefs-follow — greyed: the layout's Save asks for no note |
| `prefAutoSaveCheckBox` | Save every reduction automatically | Preferences > Saving | hosted | `expPreferencesAction` — every experiment's auto-save follows it, at once and when a file opens |
| `prefRestoreSettingsCheckBox` | Restore a file's settings when it is opened | Preferences > Saving | gap | prefs-follow — greyed: opening a file in the layout applies no workbook settings |
| `prefNguiCheckBox` | ngui (new layout, prototype) | Preferences > Layout | old GUI only | opens the older ngui prototype from the old window; greyed in the layout's Preferences |
| `prefSumAllLegacyCheckBox` | Sum All: average of normalised frames (legacy) | Preferences > Reduction options | gap | prefs-follow — greyed: the old frame list's Sum All (gap frames) |
| `prefRepeatsLegacyCheckBox` | Ref Patch repeats: average (legacy) | Preferences > Reduction options | gap | prefs-follow — greyed: the layout merges no repeated scans |
| `prefGisaxsRawCheckBox` | GISAXS: raw counts (legacy) | Preferences > Reduction options | hosted | `expPreferencesAction` — greyed: the old GUI's only; the layout's GISAXS follows the norm badge and the absorbers badge (2027-01-01) |
| `prefMcaFitLegacyCheckBox` | Fluorescence fit: legacy Fit dialog | Preferences > Reduction options | gap | mca-fit-options — in the old window's Fit setup sub-tab since #738, not in Preferences; the layout cannot set it |
| `prefMcaFitDataWeightsCheckBox` | Fit lines: data weights (legacy) | Preferences > Reduction options | hosted | `interimDataWeightsCheckBox` — Settings › Experiment options (interim) › Fluorescence: Data weights, the same preference, which the layout's Fit lines takes when a file opens (#961 batch C) |
| `prefMcaPymcaCheckBox` | Fit lines: PyMca beside (SNIP 15) | Preferences > Reduction options | gap | mca-fit-options — in the old window's Fit setup sub-tab since #738, not in Preferences; the layout cannot set it |
| `prefMcaPymcaEachCheckBox` | PyMca beside: each spectrum alone | Preferences > Reduction options | gap | mca-fit-options — in the old window's Fit setup sub-tab since #738, not in Preferences; the layout cannot set it |
| `prefMcaFitRecommendedCheckBox` | Choose the fit method from the conditions (experimental) | Preferences > Reduction options | hosted | `fluoRecommendedCheckBox`, `interimRecommendedCheckBox` — From the conditions box of Fluorescence > Reduce & fit; the preference, each file's start, in Settings › Experiment options (interim) |
| `prefBurnLegacyCheckBox` | Burn test: show the Legacy tab | Preferences > Reduction options | gap | prefs-follow — greyed: the old burn dialog's Legacy tab |
| `prefBadgesComboBox` | State badges: on / when not default / off | Preferences > Layout | hosted | `expPreferencesAction` — the layout's status-bar badges follow it, at once |
| `prefPatchFoilPriorCheckBox` | Foil prior | Preferences > Ref Patch | hosted | `expPreferencesAction`, `interimFoilPriorCheckBox` — Reflectivity's next reduction takes it; its recipe names it when off |
| `prefPatchBetweenScansCheckBox` | Between-scan error | Preferences > Ref Patch | hosted | `reflBetweenScansCheckBox`, `expPreferencesAction` — between-scan step error box of Reflectivity > Patching; File › Preferences… sets it for each file opened |
| `prefPatchOutputComboBox` |  | Preferences > Ref Patch | gap | prefs-follow — greyed: the layout's patch gives the stitched curve |
| `prefLowBackgroundSpinBox` | One count more per box below … background counts per box | Preferences > Reflectivity errors | hosted | `expPreferencesAction`, `interimLowBackgroundSpinBox` — Reflectivity's next reduction takes it; its recipe names it when not 3.5 |
| `prefMapDisplayComboBox` |  | Preferences > Plotting | gap | prefs-follow — greyed: the layout's maps draw their pixels as they are |
| `prefMapExportComboBox` |  | Preferences > Plotting | gap | prefs-follow — greyed: the layout's maps draw their pixels as they are |
| `prefPlotLineWeightComboBox` |  | Preferences > Plotting | gap | prefs-follow — greyed: the layout's figures keep their own line widths |
| `prefPilatusFfLegacyCheckBox` | PILATUS3: as camserver stored, sqrt errors (legacy) | Preferences > Reduction options | hosted | `normFlatFieldStoredRadioButton` — Monitors and detectors › Pilatus: Flat field, the layout's own setting, whose default follows this row; the row stays greyed in the layout's Preferences (#918) |
| `prefRefKeepSaturatedCheckBox` | Ref Patch: keep points with saturated pixels | Preferences > Reduction options | hosted | `expPreferencesAction`, `interimKeepSaturatedCheckBox` — Reflectivity's next reduction takes it; its recipe names it when on |
| `prefWorkerProcessesCheckBox` | Fits on worker processes | Preferences > Reduction options | hosted | `expPreferencesAction` — the layout's reductions use the program's worker processes, which the layout opened alone starts when it is on; a change starts or stops them |
| `prefOrsoNameLineEdit` | ORSO header: Name | Preferences > ORSO header | hosted | `expPreferencesAction` — File › Export…'s ORSO files name it |
| `prefOrsoAffiliationLineEdit` | ORSO header: Affiliation | Preferences > ORSO header | hosted | `expPreferencesAction` — File › Export…'s ORSO files name it |
| `prefClosePushButton` | Close | Preferences | hosted | `expPreferencesAction` — the Close button of File › Preferences… |
| `refpatchsamescan` | Dialog | Dialog (identical scans) | gap | patching — merging or dropping identical scans before a patch is not in the layout |
| `refpatchsamescan.mergePushButton` | Merge | Dialog (identical scans) | gap | patching — merging or dropping identical scans before a patch is not in the layout |
| `refpatchsamescan.dropPushButton` | Drop | Dialog (identical scans) | gap | patching — merging or dropping identical scans before a patch is not in the layout |
| `refpatchsamescan.dropLineEdit` | 0 | Dialog (identical scans) | gap | patching — merging or dropping identical scans before a patch is not in the layout |
| `refpatchsamescan.nextPushButton` | Next>> | Dialog (identical scans) | gap | patching — merging or dropping identical scans before a patch is not in the layout |
| `refpatchsamescan.plotWidget` |  | Dialog (identical scans) | gap | patching — merging or dropping identical scans before a patch is not in the layout |
| `refpatch` | Dialog | Dialog (Reflectivity Patch) | hosted | `reflJoinTree`, `reflPatchingPage` — Patching: the joins worked through in the page (the dialog replaced, #882) |
| `refpatch.Label` | Reflectivity Patch between Scans 6 and 7 | Dialog (Reflectivity Patch) | hosted | `reflPatchingPage` — the join on show's label on the patched curve and the numbers box of its close-up on Patching |
| `refpatch.plotWidget` |  | Dialog (Reflectivity Patch) | hosted | `reflPatchingPage` — the join on show's close-up with the residuals on Patching |
| `refpatch.dropPushButton` | Drop | Dialog (Reflectivity Patch) | hosted | `reflJoinApplyPushButton` — Apply on Patching leaves the unticked points out |
| `refpatch.restoreAllPushButton` | Restore all | Dialog (Reflectivity Patch), right of the drop field | hosted | `reflJoinRestorePushButton` — Restore this join's drops on Patching |
| `refpatch.dropLineEdit` | 0 | Dialog (Reflectivity Patch) | hosted | `reflJoinTree` — the in/out ticks of the join's points in Patching's list |
| `refpatch.knownRatioLabel` | fit +/-0.4%, foils +/-1.5% | Dialog (Reflectivity Patch) | hosted | `reflJoinFactor_known` — the foils' ratio among the scale choices on Patching |
| `refpatch.knownRatioCheckBox` | Known ratio | Dialog (Reflectivity Patch) | hosted | `reflJoinFactor_known` — the foils' ratio among the scale choices on Patching |
| `refpatch.nextPushButton` | Next>> | Dialog (Reflectivity Patch) | hosted | `reflJoinNextPushButton` — Next on Patching: accept this join, go to the next |
| `refpatch.backPushButton` | << Back | Dialog (Reflectivity Patch) | hosted | `reflJoinBackPushButton` — Back on Patching: the join before |
| `refpatch.cancelPushButton` | Cancel | Dialog (Reflectivity Patch) | hosted | `reflJoinCancelPushButton` — Discard on Patching: the join's changes not applied |
| `refpatch.joinTableWidget` | Join \| Scans \| Factor \| ± % \| From \| Dropped \| Note | Dialog (Reflectivity Patch), under the buttons | hosted | `reflJoinTree` — Patching's one list of the joins and their points |
| `pdburn` | Dialog | Burn test dock | gap | burn — no burn test dock options in the layout |
| `burnTabWidget` | Trends \| Legacy | Burn test dock | gap | burn — no burn test dock options in the layout |
| `burnCompareTable` | Compare models: one row per quantity and model | Burn test dock > Compare models | gap | burn — no table of every model side by side |
| `burnConstantCheckBox` | constant | Burn test dock > Trends | gap | burn — the burn page always fits all models |
| `burnLinearCheckBox` | linear | Burn test dock > Trends | gap | burn — the burn page always fits all models |
| `burnExponentialCheckBox` | exponential | Burn test dock > Trends | gap | burn — the burn page always fits all models |
| `burnDoubleExponentialCheckBox` | double exp. | Burn test dock > Trends | gap | burn — the burn page always fits all models |
| `burnEstimatorComboBox` | Estimator | Burn test dock > Trends | gap | burn — no burn test dock options in the layout |
| `burnErrorsComboBox` | Errors | Burn test dock > Trends | gap | burn — no burn test dock options in the layout |
| `burnScanComboBox` | S# … | Burn test dock > Trends, second row | hosted | `reflBurnComboBox` — Burn scan chooser of Reflectivity > Dynamics & burn |
| `burnAxisComboBox` | Axis: time \| dose | Burn test dock > Trends, second row | gap | burn — no time or dose axis choice |
| `burnDoseUnitComboBox` | Dose in: photons \| Monc counts | Burn test dock > Trends, second row | gap | burn — no dose unit choice |
| `burnBeamWidthLineEdit` | Beam (mm) width | Burn test dock > Trends, second row | gap | burn — no typed beam size |
| `burnDoseSummaryLabel` | Dose: peak 5.98e+12, average 2.34e+12 photons/mm2 over 51.9 mm2 (90 % of the dose) | Burn test dock > Trends, second row | gap | burn — no dose summary |
| `burnBeamHeightLineEdit` | × height | Burn test dock > Trends, second row | gap | burn — no typed beam size |
| `burnFastModeCheckBox` | Fast mode | Burn test dock > Trends, second row | gap | burn — no burn test dock options in the layout |
| `burnVerdictQuantityComboBox` | Compare: Intensity \| FWHM \| Position | Burn test dock > Dose or time | gap | burn — no dose or time verdict |
| `burnStripSpinBox` | Strip scatter ρ % | Burn test dock > Dose or time | gap | burn — no dose or time verdict |
| `burnVerdictPlotWidget` | against time \| against the dose | Burn test dock > Dose or time | gap | burn — no dose or time verdict plot |
| `burnVerdictLabel` | Dose: the change follows the dose (beam damage); β = … | Burn test dock > Dose or time | gap | burn — no dose or time verdict |
| `burnTimeComboBox` | Time | Burn test dock > Trends | gap | burn — no burn test dock options in the layout |
| `burnThresholdSpinBox` | Change | Burn test dock > Trends | gap | burn — no setting of the change that matters |
| `burnPositionLimitCheckBox` | Position in limit | Burn test dock > Trends | gap | burn — no burn test dock options in the layout |
| `burnAutoPeakCheckBox` | Auto peak | Burn test dock > Trends | gap | burn — no burn test dock options in the layout |
| `burnRowsAutoCheckBox` | Rows from frame | Burn test dock > Trends | gap | burn — no burn test dock options in the layout |
| `burnRowsLineEdit` |  | Burn test dock > Trends | gap | burn — no burn test dock options in the layout |
| `burnAnalysePushButton` | Analyse | Burn test dock > Trends | hosted | `reflBurnPushButton`, `fluoDynamicsRunPushButton` — Burn test and Run buttons of the Dynamics pages |
| `burnSavePushButton` | Save | Burn test dock > Trends | gap | burn — Reflectivity > Dynamics does not save the burn test |
| `burnExportPushButton` | Export | Burn test dock > Trends, left of Save | hosted | `expExportAction` — File › Export… writes the burn test on show of Reflectivity › Dynamics & burn and Fluorescence › Dynamics as the _burn.txt and _burn_trends.txt pair, with its provenance (#961 row 8); a saved one as its columns (.txt, under Other) |
| `burnTrendPlotWidget` |  | Burn test dock > Trends | hosted | `reflectivity/dynamics:can`, `fluorescence/dynamics:can` — trend plot of the Dynamics pages |
| `burnResultLabel` |  | Burn test dock > Trends | hosted | `reflBurnVerdictLabel` — verdict card of Reflectivity > Dynamics & burn |
| `pdburn.plotWidget` |  | Burn test dock > Legacy | gap | burn — no Legacy burn plot |
| `pdburn.refPushButton` | REF | Burn test dock > below tabs | gap | burn — no Legacy burn |
| `pdburn.gidComboBox` | GID | Burn test dock > below tabs | gap | burn — no Legacy burn |
| `pdburn.rangeLineEdit` | Qxy range (single peak only) | Burn test dock > below tabs | gap | burn — no Qxy range for the burn |
| `pdburn.closePushButton` | Close | Burn test dock > below tabs | gap | burn — no burn dock to close |
| `gidWorksheetDialog` | GID patching worksheet | GID patching worksheet | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidColumnsSpinBox` | columns | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidRowMinSpinBox` | rows from | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidRowMaxSpinBox` | to | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidQzDecimalsSpinBox` | Qz decimals | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidDthDecimalsSpinBox` | angle decimals | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidAreaCheckBox` | Area correction | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidHardSlitSpinBox` | hard slit mm | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidPolCheckBox` | Polarisation | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidVJoinKindComboBox` | vertical join | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidDistanceLabel` | sample-detector | GID patching worksheet > Settings | hosted | `gidReduceFactsLabel` — the facts line: Qz levels, distance used and how |
| `gidDistanceComboBox` | calibrated per set (header where it cannot be) / the header value | GID patching worksheet > Settings | hosted | `gidReduceDistanceComboBox` — the Distance box of GID > Reduce |
| `gidNormaliseComboBox` | Normalise | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidAbsorberLabel` | not applied | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidPinholeCheckBox` | Pinhole: angle per column | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidPinholeDistSpinBox` | S4-detector mm | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidFitDistancePushButton` | Fit | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidFitLabel` |  | GID patching worksheet > Settings | hosted | `gidReduceFactsLabel` — the facts line: Qz levels, distance used and how |
| `gidArmCheckBox` | Arm correction | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidResponseComboBox` | response | GID patching worksheet > Settings | hosted | `gidReduceResponseComboBox` — the Response box of GID > Reduce |
| `gidBeamFwhmSpinBox` | FWHM um | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidBeamCentreSpinBox` | centre mm | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidBeamCentreFitCheckBox` | fit | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidBeamHFwhmSpinBox` | horizontal mm | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidApplyJoinsCheckBox` | Apply join factors | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidUnmatchedLevelsCheckBox` | Join levels without overlap (unscaled) | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidFootprintComboBox` | footprint | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidTransverseComboBox` | 2theta range | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidMinFramesSpinBox` | min frames | GID patching worksheet > Settings | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidLevelsLabel` |  | GID patching worksheet | hosted | `gidReduceFactsLabel` — the facts line: Qz levels, distance used and how |
| `gidJoinTable` | join \| direction \| from \| to \| points \| factor \| chi2/dof | GID patching worksheet | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidLiveCheckBox` | Update the map on every change | GID patching worksheet | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidWorksheetPatchPushButton` | Patch | GID patching worksheet | hosted | `gidReduceReducePushButton` — the Reduce button of GID > Reduce |
| `gidDefaultsPushButton` | Defaults | GID patching worksheet | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic): the old worksheet (Worksheet…), docked in the layout |
| `gidClosePushButton` | Close | GID patching worksheet | old GUI only | closes the worksheet window; the layout has no such window |
| `pdformfac` | Dialog | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdformfac.sphCheckBox` | Sphere | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdformfac.sphLineEdit` | r (angstrom) | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdformfac.ellCheckBox` | Ellipsoid | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdformfac.ellXYLineEdit` | r_xy (angstrom) | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdformfac.ellZLineEdit` | r_z (angstrom) | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdformfac.updatePushButton` | Update Plot | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdformfac.okPushButton` | OK | Dialog (Pilatus GID Form Factor Setup) | hosted | `gidComboBox` — GID › Map & cuts (classic): Form Factor in its GID menu, the old dialog over the layout |
| `pdgioxs` | Dialog | Dialog (GIOXS) | hosted | `gixosReducePage` — GIXOS > Reduce & fit makes the same profiles |
| `pdgioxs.frameLineEdit` | ave frames | Dialog (GIOXS) | hosted | `gixosReduceAveFrameLineEdit` — Average frames box |
| `pdgioxs.pointLineEdit` | ave points | Dialog (GIOXS) | hosted | `gixosReduceAvePointSpinBox` — Average points box |
| `pdgioxs.runPushButton` | RUN | Dialog (GIOXS) | hosted | `gixosReduceReducePushButton` — the Reduce button |
| `pdgioxs.savePushButton` | Export | Dialog (GIOXS) | hosted | `expExportAction` — File › Export… writes GIXOS Reduce & fit's profiles on show (_gio.txt, _bg_gio.txt) |
| `pdgioxs.closePushButton` | CLOSE | Dialog (GIOXS) | old GUI only | closes the dialog; the profiles are a page of the layout |
| `pdgioxs.plotWidget` |  | Dialog (GIOXS) | hosted | `gixos/reduce:canG` — the GIOXS profiles plot |
| `mcamerge` | Dialog | Dialog (Merge window) | gap | mca-integral — merging integral rows by an x window is not in the layout |
| `mcamerge.resLineEdit` | 0 | Dialog (Merge window) | gap | mca-integral — merging integral rows by an x window is not in the layout |
| `mcamerge.okPushButton` | OK | Dialog (Merge window) | gap | mca-integral — merging integral rows by an x window is not in the layout |
| `mcamerge.cancelPushButton` | Cancel | Dialog (Merge window) | gap | mca-integral — merging integral rows by an x window is not in the layout |
| `cutFitDialog` | Peak fit options | Peak fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `mcaFitDialog` | Fluorescence line fit options | Fluorescence line fit options | gap | mca-fit-options — line width, noise and escape choices are not editable in the layout |
| `cutFitShapeComboBox` | Shape | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitBackgroundComboBox` | Background | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitNumberSpinBox` | Peaks per cut (0 = automatic) | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitMaxSpinBox` | At most | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitProminenceSpinBox` | Sensitivity (sigma) | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitWindowSpinBox` | Window half width (0 = automatic) | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitFwhmSpinBox` | Fixed FWHM (0 = fitted) | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitRangeLineEdit` | x range (min:max) | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitCentresLineEdit` | Centres | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitFixCheckBox` | fix the centres | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `mcaFitWidthComboBox` | Line width | Fluorescence line fit options | gap | mca-fit-options — line width, noise and escape choices are not editable in the layout |
| `mcaFitNoiseSpinBox` | Detector noise (FWHM) | Fluorescence line fit options | gap | mca-fit-options — line width, noise and escape choices are not editable in the layout |
| `mcaFitEscapeComboBox` | Si escapes | Fluorescence line fit options | gap | mca-fit-options — line width, noise and escape choices are not editable in the layout |
| `cutFitResultLabel` |  | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitNowPushButton` | Fit now | Peak fit options / Fluorescence line fit options | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `cutFitSavePushButton` | Export results... / Save to workbook | Peak fit options / Fluorescence line fit options | hosted | `expExportAction` — File › Export… writes GID Reduce & fit's peak table on show (_peaks.txt); its workbook save is the Save buttons |
| `peakfit` | Dialog | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.peakTypeComboBox` | Peak type | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.numberOfPeakSpinBox` | Number of Peak | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.invCheckBox` | Inv. | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.bgSpinBox` | BG poly order | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.rangeLineEdit` | Fit range | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.peakTW` | Peak Parameters | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.bgTW` | bg Parameters | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.chiLineEdit` | Chi_Sqaure | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.fitPushButton` | Fit | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakfit.exportFitPushButton` | Export Fit | Dialog (Peak Fit Panel) | to File › Export… | the peak fit panel is gap peak-fit: File › Export… has no write-out of its fit |
| `peakfit.exportParaPushButton` | Export Para | Dialog (Peak Fit Panel) | to File › Export… | the peak fit panel is gap peak-fit: File › Export… has no write-out of its parameters |
| `peakfit.closePushButton` | Close | Dialog (Peak Fit Panel) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakpara` | Dialog | Dialog (Limits Setup) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakpara.minCB` | Min: | Dialog (Limits Setup) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakpara.maxCB` | Max: | Dialog (Limits Setup) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakpara.okPB` | OK | Dialog (Limits Setup) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `peakpara.cancelPB` | Cancel | Dialog (Limits Setup) | gap | peak-fit — peak fit options and panel are not in the layout (it fits with defaults) |
| `plotscale` | Dialog | Dialog (Plot Scale Setup) | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotscale.scaleTW` | X Factor \| X Offset \| Y Factor \| Y Offset | Dialog (Plot Scale Setup) | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotscale.closePB` | Close | Dialog (Plot Scale Setup) | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `scanInfoDialog` | Scan Details | Scan Details | gap | scan-details — no scan details window |
| `scanInfoDialog.scanInfoTextBrowser` | Full Scan Info: | Scan Details | gap | scan-details — no full SPEC text of a scan |
| `scanInfoDialog.impInfoTextBrowser` | Important Scan Info: | Scan Details | gap | scan-details — no scan digest |
| `g_l2Dialog` | Scan Details | Scan Details (g_l2 calculation) | hosted | `alignG_l2Button` — g_l2 button of Alignment > Reduce & fit |
| `g_l2Dialog.g_l2CalPushButton` | Calculate | Scan Details (g_l2 calculation) | hosted | `alignG_l2Button` — g_l2 button runs the fit |
| `g_l2Dialog.g_l2centercheckBox` | Centers: | Scan Details (g_l2 calculation) | gap | align-typed-centres — the layout uses fitted centres, no typed centres |
| `g_l3Dialog` | Scan Details | Scan Details (g_l3 calculation) | hosted | `alignG_l3Button` — g_l3 button of Alignment > Reduce & fit |
| `g_l3Dialog.g_l3CalPushButton` | Calculate | Scan Details (g_l3 calculation) | hosted | `alignG_l3Button` — g_l3 button runs the fit |
| `g_l3Dialog.g_l3centercheckBox` | Centers: | Scan Details (g_l3 calculation) | gap | align-typed-centres — the layout uses fitted centres, no typed centres |
| `absratioDialog` | Scan Details | Scan Details (absorber ratio calculation) | hosted | `alignAbsorberButton` — Absorber ratio button of Alignment > Reduce & fit |
| `progressDialog` | Wait | Wait | hosted | `gidReduceStopPushButton`, `gixosReduceStopPushButton`, `gisaxsReduceStopPushButton`, `fluoFitPushButton` — pages show their own status and Stop for a running task |
| `plotOptionsToolButton` | Plot options... | Tab bar, right corner | gap | plot-options — no plot options dialog |
| `plotOptFontSpinBox` | Font size | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptMajorComboBox` | Major ticks | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptMinorComboBox` | Minor ticks | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptDirectionComboBox` | Tick direction | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptMirrorComboBox` | Ticks on all sides | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptGridComboBox` | Grid | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptResetPushButton` | As drawn | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptClosePushButton` | Close | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptTabLabel` | Plots of the <tab> tab | Plot options, top | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptIndexCheckBox` | Index numbers | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptAxesToolButton` | One-off editor... | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptPagesTabWidget` | Text and ticks \| Legend and lines \| This plot | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptTickNumComboBox` | Tick numbers | Plot options > Text and ticks | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptLegendComboBox` | Legend | Plot options > Legend and lines | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptLegendLocComboBox` | Legend place | Plot options > Legend and lines | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptLegendFrameComboBox` | Legend frame | Plot options > Legend and lines | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptLineWidthSpinBox` | Line width | Plot options > Legend and lines | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptMarkerSizeSpinBox` | Marker size | Plot options > Legend and lines | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptTitlesComboBox` | Titles | Plot options > Legend and lines | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptPlotComboBox` | Plot | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptTitleLineEdit` | Title | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptXLabelLineEdit` | X label | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptYLabelLineEdit` | Y label | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptXFixedCheckBox` | fixed (X range) | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptXMinLineEdit` | X range from | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptXMaxLineEdit` | X range to | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptYFixedCheckBox` | fixed (Y range) | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptYMinLineEdit` | Y range from | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptYMaxLineEdit` | Y range to | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptViewPushButton` | Use the current view | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveListWidget` | Curves | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveMatchComboBox` | Keep | Plot options > This plot > Curves | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveColorComboBox` | Colour | Plot options > This plot > Curves | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveStyleComboBox` | Line | Plot options > This plot > Curves | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveWidthSpinBox` | Width | Plot options > This plot > Curves | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveMarkerComboBox` | Marker | Plot options > This plot > Curves | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveSizeSpinBox` | Size | Plot options > This plot > Curves | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptCurveResetPushButton` | Curve as drawn | Plot options > This plot > Curves | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptPlotResetPushButton` | Plot as drawn | Plot options > This plot | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `plotOptAllTabsPushButton` | Copy to all tabs | Plot options | gap | plot-options — plot style, scale and limits dialogs are not in the layout |
| `exportAllDialog` | Export all | File > Export all... | hosted | `expExportAction` — File › Export…, grown from Export all |
| `exportAllFolderLabel` | Into <folder>/extracted_data | Export all > top | hosted | `expExportAction` — File › Export…'s Into line: extracted_data beside the SPEC file |
| `exportAllListWidget` | R0003   reflectivity   S# 6,7,8,9   R   v2   ... | Export all | hosted | `expExportAction` — File › Export…'s tree lists the saved results under their experiments |
| `exportAllSelectAllPushButton` | Select all | Export all > under the list | hosted | `expExportAction` — ticking an experiment in File › Export…'s tree ticks all its items |
| `exportAllShownPushButton` | The one on show | Export all > under the list | hosted | `expExportAction` — File › Export… starts with the run on show of the experiment on show ticked |
| `exportAllFormatRefCheckBox` | _ref.txt | Export all > Formats | hosted | `expExportAction` — File › Export…'s _ref.txt tick |
| `exportAllFormatRrfCheckBox` | _rrf.txt | Export all > Formats | hosted | `expExportAction` — File › Export…'s _rrf.txt tick |
| `exportAllFormatOrtCheckBox` | .ort (ORSO) | Export all > Formats | hosted | `expExportAction` — File › Export…'s .ort (ORSO) tick |
| `exportAllFormatCovCheckBox` | + covariance | Export all > Formats | hosted | `expExportAction` — File › Export…'s + covariance tick |
| `exportAllFormatTxtCheckBox` | columns (.txt) | Export all > Formats | hosted | `expExportAction` — File › Export…'s columns (.txt) tick |
| `exportAllButtonBox` | Export \| Cancel | Export all > bottom | hosted | `expExportAction` — File › Export…'s Export and Close |
| `prefMcaElementsCheckBox` | Per-element fits | Preferences > Fluorescence detector | hosted | `fluoElementsCheckBox` — Per element box of Fluorescence > Reduce & fit |
| `mcaPresetComboBox` | Preset | Fit options (MCA), top | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPresetSavePushButton` | Save... | Fit options (MCA), under the preset | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPresetRenamePushButton` | Rename... | Fit options (MCA), under the preset | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPresetDeletePushButton` | Delete | Fit options (MCA), under the preset | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_sum_terms_constant` | constant | Fit options (MCA) > Sum fit (Fit lines) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_sum_terms_slope` | slope | Fit options (MCA) > Sum fit (Fit lines) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_sum_terms_curvature` | curvature | Fit options (MCA) > Sum fit (Fit lines) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_sum_terms_cubic` | cubic | Fit options (MCA) > Sum fit (Fit lines) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPileupCheckBox` | Pile-up | Fit options (MCA) > Sum fit (Fit lines), the pile-up row | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPileupTauSpinBox` | tau | Fit options (MCA) > Sum fit (Fit lines), the pile-up row | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPileupSigmaSpinBox` | ± | Fit options (MCA) > Sum fit (Fit lines), the pile-up row | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPileupAutoPushButton` | Automatic | Fit options (MCA) > Sum fit (Fit lines), the pile-up row | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_tail_on` | Tail | Fit options (MCA) > Line (per-element fits) | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_tail_held` |  | Fit options (MCA) > Line (per-element fits), beside Tail | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_step_on` | Step | Fit options (MCA) > Line (per-element fits) | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_step_held` |  | Fit options (MCA) > Line (per-element fits), beside Step | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_pull_centre_ev` | Pull on centre | Fit options (MCA) > Line (per-element fits) | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_pull_fwhm_ev` | Pull on FWHM | Fit options (MCA) > Line (per-element fits) | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_fwhm_bounds_kev_lo` | FWHM bounds | Fit options (MCA) > Line (per-element fits), FWHM bounds, low | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_line_fwhm_bounds_kev_hi` | to | Fit options (MCA) > Line (per-element fits), FWHM bounds, high | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_source` | Source | Fit options (MCA) > Background (per-element fits) | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_terms_constant` | constant | Fit options (MCA) > Background (per-element fits) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_terms_slope` | slope | Fit options (MCA) > Background (per-element fits) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_terms_curvature` | curvature | Fit options (MCA) > Background (per-element fits) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_terms_cubic` | cubic | Fit options (MCA) > Background (per-element fits) > Terms | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_scatter_on` | Scatter held | Fit options (MCA) > Background (per-element fits) | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_scatter_elastic` | elastic | Fit options (MCA) > Background (per-element fits), under Scatter held | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_scatter_compton` | Compton | Fit options (MCA) > Background (per-element fits), under Scatter held | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_scatter_rate_blur` | rate blur | Fit options (MCA) > Background (per-element fits), under Scatter held | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPresetDetectorComboBox` | Detector | Fit options (MCA) > Background (per-element fits), under Scatter held | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `mcaPreset_background_scatter_other_lines` | Other lines | Fit options (MCA) > Background (per-element fits) | gap | mca-fit-options — MCA fit presets and pile-up settings cannot be edited in the layout |
| `prefMonitorDoubtLevelComboBox` | Level | Preferences > Monitor doubt | hosted | `normMonitorRuleLevelComboBox`, `fluoExafsLevelComboBox`, `expPreferencesAction` — Monitors and detectors › Monitors: Monitor rule's level, the same preference (#961 batch C); the EXAFS box's level; File › Preferences…'s level |
| `prefMonitorDoubtTestsPushButton` | Tests and thresholds... | Preferences > Monitor doubt | hosted | `normMonitorRuleTestsPushButton`, `expPreferencesAction` — Monitors and detectors › Monitors: Monitor rule › Tests and thresholds…, the same preference (#961 batch C); File › Preferences…'s |

## dynamics

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `dynamicsTab` | Dynamics | Main window tabs, just left of Compare | hosted | `dynamicsTab` — GID > Dynamics & burn embeds the old Dynamics tab |
| `dynamicsUsePushButton` | Use selected scans | Dynamics > top | hosted | `dynamicsUsePushButton` — Run on GID Dynamics & burn, for the series chosen above |
| `dynamicsAxisComboBox` | clock (min) | Dynamics > top, after x | hosted | `dynamicsAxisComboBox` — the time or dose axis box of GID Dynamics & burn |
| `dynamicsShapeComboBox` | Gaussian | Dynamics > top, after Peak | hosted | `dynamicsShapeComboBox` — the peak shape box of GID Dynamics & burn |
| `dynamicsAllCutsCheckBox` | All cuts | Dynamics > top | hosted | `dynamicsAllCutsCheckBox` — the all-cuts tick of GID Dynamics & burn |
| `dynamicsExportPushButton` | Export | Dynamics > top | hosted | `expExportAction` — File › Export… writes GID Dynamics' run on show (_dynamics.txt); the layout runs no MCA Dynamics run |
| `dynamicsSaveWorkbookPushButton` | Save | Dynamics > top, after Export | hosted | `gidDynamicsPage` — GID Dynamics saves each run into the workbook by itself |
| `dynamicsInfoLabel` | 5 GID steps (30 frames), 4 MCA steps (16 spectra); 2 peaks; line 6.405 keV | Dynamics > top, right | hosted | `dynamicsInfoLabel` — the info line of GID Dynamics & burn |
| `dynamicsCutsPlotWidget` |  | Dynamics > left | hosted | `dynamicsCutsPlotWidget` — the cuts plot of GID Dynamics & burn |
| `dynamicsFrameListWidget` | S# 9 pt 0 · 0.17 min | Dynamics > left, under the cuts | hosted | `dynamicsFrameListWidget` — the frame list of GID Dynamics & burn |
| `dynamicsPlotWidget` |  | Dynamics > right | hosted | `dynamicsPlotWidget` — the five-panel plot of GID Dynamics & burn |

## gid_tab

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `gidTab` | GID | Main tab area, after Pilatus | hosted | `gidDynamicsPage` — GID > Dynamics & burn shows the burn test and the peaks against time |
| `gidQzLowSpinBox` | Qz summed | GID tab, top row | gap | burn — the burn test uses its default Qz band; no box for it |
| `gidQzHighSpinBox` | to | GID tab, top row | gap | burn — the burn test uses its default Qz band; no box for it |
| `gidQzAutoCheckBox` | From the mean frame | GID tab, top row | gap | burn — no choice of the burn band from the mean frame |
| `gidBurnPushButton` | Burn test | GID tab, top row | hosted | `dynamicsUsePushButton` — Run on GID Dynamics & burn starts the burn test |
| `gidPlotWidget` |  | GID tab | hosted | `gidDynamicsBurnCard` — the burn card of GID Dynamics & burn |
| `burnTab` | Burn test | Main tab area, after GID | hosted | `gidDynamicsPage` — the burn test page inside GID Dynamics & burn |
| `burnFrameSlider` | Frame | Burn test tab > Frame fits | gap | burn — no frame slider showing one frame's cut and fit |
| `burnFramePlotWidget` |  | Burn test tab > Frame fits | gap | burn — no single-frame cut and fit plot |

## left_panel

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `specFileLabel` | SpecFile: <name> | Left panel | hosted | `expSpecFileLabel` — the open file's name at the status bar's right |
| `speUpSpeFilePushButton` | Update Specfile | Left panel | hosted | `expReloadAction` — File > Reload reads the new scans |
| `liveCheckBox` | Live | Left panel | gap | live — the layout does not watch the file for new scans; Reload only |
| `scansLineEdit` | Scans: | Left panel | hosted | `expScanListWidget` — the Data dock's scan list, the one selector (the owner, 2026-12-23: "Dock only, wider"): scans are chosen there, not typed |
| `seriesComboBox` | Series: choose to select its scans | Left panel | hosted | `expScanListWidget`, `expWholeSeriesCheckBox`, `expDataTree` — a series is chosen in the Data dock: a click with Whole series, or the series selector (new) |
| `seriesWholeCheckBox` | Whole series | Left panel | hosted | `expWholeSeriesCheckBox` — Whole series above the Data dock's scan list |
| `scanListWidget` |  | Left panel | hosted | `expScanListWidget` — the Data dock's scan list, its default (Series selector (new) switches to the routed series) |
| `nextStepPushButton` | ▸ Ref Patch   S# 6-9 | Left panel, under the scan list | hosted | `expDataTree`, `expAutoReduceCheckBox` — the Data dock lists each series with its next step; reduce on arrival runs it |
| `AbsFacLineEdit` | Absorber Ratio: | Left panel | gap | absorber-ratio — no typed absorber ratio for scaling frames |
| `absFacEnergyCheckBox` | from E | Left panel | gap | absorber-ratio — no absorber ratio from energy tick |
| `imagesLabel` | Detector: / Pilatus: / Vortex: | Left panel | gap | frames — no frame list to label |
| `imageSelectAllCheckBox` | Select All | Left panel | gap | frames — no frame list to select all of |
| `gixSumCheckBox` | Sum All | Left panel | gap | frames — no Sum All of selected frames |
| `pilRejectCheckBox` | Reject outliers | Left panel, after Sum All | gap | frames — no outlier rejection of summed frames |
| `imageListWidget` |  | Left panel | gap | frames — no list of frames with S#, F#, Qz |
| `backgroundPushButton` | Background | Left panel | hosted | `gixosUseBackgroundButton`, `gisaxsUseBackgroundButton` — Use the dock's selection, in the Background box of GIXOS and GISAXS |
| `bgFacLineEdit` | Fac: | Left panel | gap | frames — no background scale factor |
| `bgIgnoreNegCheckBox` | Ignore -ve | Left panel | gap | frames — no ignore-negative tick for the background |
| `backgroundListWidget` |  | Left panel | hosted | `gixosBackgroundLineEdit`, `gisaxsBackgroundLineEdit` — the background scans box on GIXOS and GISAXS |
| `bgSelectAllCheckBox` | Select All | Left panel | gap | frames — no background list to select all of |
| `removePushButton` | Remove | Left panel | gap | frames — no removing of single frames from the background |

## mca

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `mcaTab` | MCA | MCA | hosted | `fluoReducePage` — Fluorescence > Reduce & fit is the reduction of MCA spectra |
| `mcaSpectraPanel` |  | MCA > Spectra > top | hosted | `fluoRawSpectraPanel` — the spectra plot of Fluorescence > Raw data |
| `mcaSpectraHomePushButton` | Home | MCA > Spectra (the panel's bar) | hosted | `fluoRawSpectraHomePushButton` — Home button of the Raw data spectra bar |
| `mcaSpectraBackPushButton` | Back | MCA > Spectra (the panel's bar) | hosted | `fluoRawSpectraBackPushButton` — Back button of the Raw data spectra bar |
| `mcaSpectraShowAllPushButton` | Show all | MCA > Spectra (the panel's bar) | hosted | `fluoRawSpectraShowAllPushButton` — Show all button of the Raw data spectra bar |
| `mcaSpectraSaveImagePushButton` | Save image… | MCA > Spectra (the panel's bar) | to File › Export… | File › Export… writes matplotlib figures only: the spectra panel (pyqtgraph, Fluorescence › Raw data) has no image write-out |
| `mcaCalibCheckBox` | Calib= | MCA > right | gap | mca-input — no choice of file or typed energy calibration in the layout |
| `mcaCalibConLineEdit` | 0 | MCA > right | gap | mca-input — no typed calibration terms in the layout |
| `mcaCalibLinLineEdit` | 1 | MCA > right | gap | mca-input — no typed calibration terms in the layout |
| `mcaCalibQuaLineEdit` | 0 | MCA > right | gap | mca-input — no typed calibration terms in the layout |
| `mcaOffsetCheckBox` | Offset Factor: | MCA > right | gap | plot-options — no stacking of spectra by a factor |
| `mcaOffsetLineEdit` | 1.0 | MCA > right | gap | plot-options — no stacking factor |
| `mcaNormComboBox` | Normalized by | MCA > right | gap | mca-input — the monitor to divide spectra by is fixed (Monc), not chosen on the page |
| `mcaLogXCheckBox` | LogX | MCA > right | gap | plot-options — only a log y switch exists, no log x |
| `mcaLogYCheckBox` | LogY | MCA > right | hosted | `fluoRawLogCheckBox` — Log y of Fluorescence > Raw data |
| `mcaGridCheckBox` | Grid | MCA > right | gap | plot-options — no grid switch on the spectra |
| `mcaLegendCheckBox` | Legend | MCA > right | gap | plot-options — legend on or off is not offered |
| `mcaLegendLocComboBox` |  | MCA > right | gap | plot-options — legend position is not offered |
| `mcaLinesComboBox` | No lines | MCA > right, after the legend's place | hosted | `fluoRawElementComboBox` — Lines of: marks an element's lines and the scatter on Raw data |
| `mcaExportPushButton` | Export Spectrum | MCA > right | to File › Export… | File › Export… has no write-out of the normalised spectra |
| `mcaSpectraSaveWorkbookPushButton` | Save | MCA > right, beside Export Spectrum | hosted | `fluoSavePushButton` — Save of Reduce & fit puts the result in the workbook |
| `mcaFitPushButton` | Fit | MCA > right | gap | peak-fit — no legacy peak fit panel on one spectrum |
| `mcaFitAllPushButton` | Fit All | MCA > right | gap | peak-fit — no legacy peak fit panel for every spectrum |
| `mcaFitLinesPushButton` | Fit lines | MCA > right | hosted | `fluoFitPushButton` — Fit lines of Reduce & fit |
| `mcaFitOptionsPushButton` | Fit options... | MCA > right | gap | mca-fit-options — the line fit options dialog is not in the layout |
| `mcaSumAllPushButton` | Sum All | MCA > right | hosted | `fluoFitPushButton`, `fluoRangeLineEdit` — Fit lines with an empty range gives the window sums only |
| `mcaRanLineEdit` | Range: | MCA > right | hosted | `fluoRangeLineEdit` — Range (eV) of Reduce & fit |
| `mcaAcceptPushButton` | Accept | MCA > right | gap | peak-fit — no accept of a legacy peak fit area |
| `mcaXAxisComboBox` | X-axis | MCA > right | hosted | `fluoXComboBox` — x of Reduce & fit: Frame, Qz or Energy |
| `mcaDelPushButton` | Delete | MCA > right | gap | mca-integral — no editable list of integral rows |
| `mcaMergePushButton` | Merge | MCA > right | gap | mca-integral — no merge of close points |
| `mcaExportIntPushButton` | Export Integral | MCA > right | to File › Export… | the MCA integral rows (gap mca-integral) have no write-out in File › Export… |
| `mcaSaveWorkbookPushButton` | Save | MCA > right | hosted | `fluoSavePushButton` — Save of Reduce & fit puts the integral and fits in the workbook |
| `mcaDataListWidget` |  | MCA > right | gap | mca-integral — no table of the integral rows (x, intensity, error) |
| `mcaIntPlotMplWidget` |  | MCA > bottom | hosted | `fluorescence/reduce:canI` — the I against x plot of Reduce & fit |
| `mcaAddFilePushButton` | Add Files | MCA > right > files | gap | files — no overlay of integral files from disk |
| `mcaRemoveFilePushButton` | Remove Files | MCA > right > files | gap | files — no overlay of integral files from disk |
| `mcaFileListWidget` |  | MCA > right > files | gap | files — no overlay of integral files from disk |
| `mcaCheckSpectrumSpinBox` | spectrum | MCA > Fit check sub-tab, top | hosted | `fluoCheckSpinBox` — spectrum picker of the Fit check |
| `mcaCheckPlayPushButton` | Play | MCA > Fit check sub-tab, top | gap | mca-check — no Play through every fit |
| `mcaCheckPartnerSpinBox` | partner ± | MCA > Fit check sub-tab, top | gap | mca-check — no partner window setting on the page |
| `mcaElement1CheckBox` | 1 | MCA > right, under Fit lines | gap | mca-elements — no choice of detector elements in the layout |
| `mcaElement2CheckBox` | 2 | MCA > right, under Fit lines | gap | mca-elements — no choice of detector elements in the layout |
| `mcaElement3CheckBox` | 3 | MCA > right, under Fit lines | gap | mca-elements — no choice of detector elements in the layout |
| `mcaElement4CheckBox` | 4 | MCA > right, under Fit lines | gap | mca-elements — no choice of detector elements in the layout |
| `mcaElement5CheckBox` | 5 | MCA > right, under Fit lines | gap | mca-elements — no choice of detector elements in the layout |
| `mcaElement6CheckBox` | 6 | MCA > right, under Fit lines | gap | mca-elements — no choice of detector elements in the layout |
| `mcaElement7CheckBox` | 7 | MCA > right, under Fit lines | gap | mca-elements — no choice of detector elements in the layout |
| `mcaElementsAllPushButton` | All | MCA > right, under Fit lines | gap | mca-elements — no All elements button |
| `mcaElementsCentrePushButton` | Centre | MCA > right, under Fit lines | gap | mca-elements — no Centre element button |
| `mcaShowElementsCheckBox` | Elements | MCA > right, under Fit lines | gap | mca-elements — no switch for which results the I plot shows |
| `mcaShowSumCheckBox` | Sum | MCA > right, under Fit lines | gap | mca-elements — no switch for which results the I plot shows |
| `mcaShowCombinedCheckBox` | Combined | MCA > right, under Fit lines | gap | mca-elements — no switch for which results the I plot shows |
| `mcaShowRatioCheckBox` | Ratio | MCA > right, under Fit lines | gap | mca-elements — no element over sum ratio switch |
| `mcaCheckSpectrumSpinBox1` | spectrum | MCA > Fit check > Elements sub-tab, top | hosted | `fluoCheckSpinBox` — spectrum picker also drives the Elements panels |

## menus

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `menuFile` | File | Menu bar | hosted | `expOpenAction` — the layout has its own File menu |
| `actionOpen_Spec_File` | Open Spec File | Menu bar > File | hosted | `expOpenAction` — File > Open SPEC file |
| `actionExportAll` | Export all... | Menu bar > File | hosted | `expExportAction` — File › Export… lists the saved results and writes them in the formats ticked |
| `actionPreferences` | Preferences... | Menu bar > File | hosted | `expPreferencesAction` — File › Preferences… of the layout |
| `actionQuit` | Quit | Menu bar > File | hosted | `ExperimentLayoutWindow` — File > Close closes the layout window |
| `menuCalculations` | Calculations | Menu bar | hosted | `alignG_l2Button`, `alignG_l3Button`, `alignAbsorberButton` — the three calculations are buttons of Alignment > Reduce & fit |
| `actionG_l2` | g_l2 | Menu bar > Calculations | hosted | `alignG_l2Button` — g_l2 button of Alignment > Reduce & fit |
| `actionG_l3` | g_l3 | Menu bar > Calculations | hosted | `alignG_l3Button` — g_l3 button of Alignment > Reduce & fit |
| `actionAbs_ratio` | abs ratio | Menu bar > Calculations | hosted | `alignAbsorberButton` — Absorber ratio button of Alignment > Reduce & fit |
| `menuTools` | Tools | Menu bar | hosted | `expToolsMenu` — the layout's Tools menu: the catalogue, Studies and Compress frames |
| `actionToolsWindow` | All tools… | Menu bar > Tools | hosted | `actionToolsWindow` — Tools › All tools… of the layout |
| `menuHelp` | Help | Menu bar | hosted | `expHelpMenu` — the layout has its own Help menu |
| `actionDocumentation` | Documentation | Menu bar > Help | hosted | `expDocumentationAction` — Help › Documentation of the layout |
| `actionAbout` | About | Menu bar > Help | hosted | `expAboutAction` — Help › About of the layout |
| `menuView` | View | Menu bar | hosted | `expViewMenu` — the layout has its own View menu |
| `messageDock_toggleViewAction` | Messages | Menu bar > View | hosted | `expPaneAction_messages` — View > Messages of the layout |
| `scriptDock_toggleViewAction` | Script | Menu bar > View | hosted | `expPaneAction_script` — View > Script of the layout |
| `errorDock_toggleViewAction` | Errors | Menu bar > View | hosted | `expPaneAction_errors` — View > Errors of the layout (the pane holds no settings yet) |
| `actionGiveUpWriteAccess` | Give up the workbook's write access | Menu bar > File | gap | write-access — no giving up of the workbook write access |
| `actionAskWriteAccess` | Ask for the workbook's write access | Menu bar > File; the yellow light's right-click menu | gap | write-access — no asking for the workbook write access |
| `actionFitResiduals` | Residuals above fits | Menu bar > View | gap | plot-options — no switch for residual panels above fits |
| `actionExperimentLayouts` | Switch to the Experiment layout | Menu bar > View | old GUI only | switches from the old GUI to the layout, the default window since the flip; the layout's View › Switch to the old GUI goes back |

## panes

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `PlotWidget` | SpecPlot \| Pilatus \| Reflectivity \| Line/Area Cuts \| MCA \| Plot \| 2D_Plot \| Compare \| Timeline | Main window (right of the left panel) | old GUI only | the old window's own tab bar; the layout has its own main tabs |
| `messageDock` | Messages | Bottom dock (tabbed with Script and Errors) | hosted | `expPanesDock`, `expPane_messages` — the Messages pane of the bottom dock |
| `messageDotLabel` |  | Status bar, left of the badges | hosted | `expMessageDotLabel` — the red dot of the layout's status bar |
| `lastMessageLabel` | (the latest warning) | Status bar, left of the badges | hosted | `expLastMessageLabel` — the latest warning in the layout's status bar |
| `messagesToolButton` | Messages ▴ | Status bar, left of the badges | hosted | `expMessagesToolButton` — the Messages button of the layout's status bar |
| `statusProgressCancelButton` | Cancel | Status bar, right of the progress bar, left of the Messages button | hosted | `gidReduceStopPushButton`, `gixosReduceStopPushButton`, `gisaxsReduceStopPushButton`, `fluoFitPushButton` — Stop buttons of the reduce pages end a running task |
| `messageView` |  | Messages pane | hosted | `expPaneView_messages` — the Messages pane's text |
| `scriptDock` | Script | Bottom dock (tabbed with Messages and Errors) | hosted | `expPane_script` — the Script pane of the bottom dock |
| `scriptView` |  | Script pane | hosted | `expPaneView_script` — the Script pane's text: the recipe of the result on show |
| `errorDock` | Errors | Bottom dock (tabbed with Messages and Script) | hosted | `expPaneView_errors` — the Errors pane at the bottom: the experiment on show's model |
| `errorModeComboBox` | Error model | Errors pane | hosted | `expErrorsModelComboBox`, `reflErrorsComboBox` — Model of the Errors pane, each experiment's own (also Reflectivity > Reduce & fit) |
| `countingScaleLineEdit` | Counting scale | Errors pane | hosted | `expErrorsCountingScale` — Counting scale of the Errors pane |
| `excessFractionLineEdit` | Excess fraction (%) | Errors pane | hosted | `expErrorsExcessFraction` — Excess X of the Errors pane |
| `monitorKindComboBox` | Monitor model | Errors pane | hosted | `expErrorsMonitorKind` — the monitor's model, one for every experiment |
| `errorModel_sigma` | Monitor sigma (%) | Errors pane | hosted | `expErrorsMonitor_sigma` — the monitor's sigma, every experiment's |
| `errorModel_sigma_scan` | Scan scatter (%) | Errors pane | hosted | `expErrorsMonitor_sigma_scan` — the monitor's scan scatter, shared |
| `errorModel_width` | t width | Errors pane | hosted | `expErrorsMonitor_width` — the monitor's width, every experiment's |
| `errorModel_nu` | t nu | Errors pane | hosted | `expErrorsMonitor_nu` — the monitor's nu, every experiment's |
| `errorModel_f` | Floor f | Errors pane | hosted | `expErrorsMonitor_f` — the monitor's f, every experiment's |
| `errorModel_sigma_dark` | Dark sigma | Errors pane | hosted | `expErrorsMonitor_sigma_dark` — the monitor's dark sigma, shared |
| `errorModel_g` | Quanta per count g | Errors pane | hosted | `expErrorsMonitor_g` — the monitor's g, every experiment's |
| `errorModelLabel` | legacy (per-pixel I/M^2 + I^2/M^3) ... | Errors pane | hosted | `expErrorsDescribe` — the model in words, under the Errors pane |
| `errorsBadgeLabel` | legacy errors \| budget errors | Status bar, right | hosted | `expBadgeBar` — the page's error model badge, and the shared monitor's on every page; a click opens the Errors pane |
| `normBadgeLabel` | / Monc / gain \| / Monc \| / Monc Photons | Status bar, right | hosted | `expBadgeBar` — the norm badge, a core badge on every experiment's page |
| `normMenu` |  | Status bar, from the norm badge | hosted | `normBadgeMenu`, `normDialog` — the norm badge drops down the divide-by choices and opens Monitors and detectors, on every page (#918, #921) |
| `normMoncAction` | Monc | Norm badge menu > Monitor, on every tab | hosted | `normByMoncRadioButton` — Monitors and detectors › Monitors: Divide by, one setting for every experiment (#921) |
| `normPhotonsAction` | Monc Photons (per incident photon) | Norm badge menu > Monitor, on every tab | hosted | `normByPhotonsRadioButton` — Monitors and detectors › Monitors: Divide by Monc Photons (#921) |
| `normGainAction` | Monc gain correction | Norm badge menu > Monitor, on every tab | hosted | `normGainMoncCheckBox` — Monitors and detectors › Monitors: Gain correction (#921) |
| `normSpecAction` | Normalize | Norm badge menu > SpecPlot | hosted | `normBadgeMenu` — the norm badge's drop-down: what every experiment divides by, Alignment's curves too (#921) |
| `normPerSecondAction` | per s | Norm badge menu > SpecPlot | gap | scan-plot — no counts-per-second tick |
| `patchBadgeLabel` | joint patch \| legacy patch | Status bar, right | hosted | `expBadgeBar` — Reflectivity's patch badge; a click shows its control |
| `readOnlyLightLabel` | read-only | Status bar, right of the state badges | gap | write-access — no read-only light for the workbook |
| `worksheetDock` | GID patching worksheet | Main window, right of the tab area, tabbed with the fit options | gap | patching — no GID patching worksheet |
| `cutfitDock` | Peak fit options | Main window, right of the tab area, tabbed with the others | hosted | `cutFitOptionsPushButton` — GID › Map & cuts (classic) › Cuts: the old Fit options… dock, shown in the layout; the other pages still lack it |
| `mcafitDock` | Fluorescence line fit options | Main window, right of the tab area, tabbed with the others | gap | mca-fit-options — no line fit options dock |
| `statusBar` |  | Bottom of the window | hosted | `expBadgeBar`, `expMessagesToolButton` — the badges and Messages; live notices come with Live |

## pilatus

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `pilatusTab` | Pilatus | Pilatus | hosted | `reflRawPage`, `gidRawPage`, `gisaxsRawPage`, `gixosRawPage` — each experiment's Raw data page shows its frames |
| `pilSpecCheckBox` | DB Pos[x,y]: | Pilatus | hosted | `gisaxsReduceUseSpecCheckBox` — the GISAXS Use SPEC values tick (beam position and distance) |
| `pilDBPosLineEdit` |  | Pilatus | hosted | `gisaxsRawDBPosLineEdit`, `gisaxsReduceDBPosLineEdit` — the GISAXS direct-beam pixel boxes |
| `pilSDDistLineEdit` | SD Dist(mm): | Pilatus | hosted | `gisaxsRawDistanceLineEdit`, `gisaxsReduceDistanceLineEdit`, `gidReduceDistanceComboBox` — the distance boxes of GISAXS and GID |
| `pilBPCiteSpinBox` | Bad Pix Corr. Iter. | Pilatus | hosted | `normBadPixelIterationsSpinBox` — Monitors and detectors › Pilatus: the bad-pixel pass, one setting for every experiment (#918) |
| `pilBPCfacSpinBox` | factor | Pilatus | hosted | `normBadPixelFactorSpinBox` — Monitors and detectors › Pilatus: the bad-pixel factor, one setting for every experiment (#918) |
| `pilAxesComboBox` | Axes: | Pilatus | gap | plot-options — no choice of image axes (pixels, angles, Q, real space) |
| `pilCMapComboBox` | CMap: | Pilatus | gap | plot-options — no colour map choice |
| `pilAspectComboBox` | Aspect: | Pilatus | gap | plot-options — no aspect choice |
| `pilMplWidget` |  | Pilatus | hosted | `reflRawFramePanel`, `gid/raw:canF`, `gisaxs/raw:canF`, `gixos/raw:canF` — the frame views of the Raw data pages |
| `pilRoiPanel` |  | Pilatus, beside the frame (splitter) | hosted | `reflRawFramePanel`, `reflRawZoomCheckBox`, `reflAtlasRoiImage` — the boxes on the raw frame, zoom on ROI, and the atlas close-up |
| `pilRoiLogCheckBox` | Log | Pilatus > ROI close-up | hosted | `reflAtlasRoiLogCheckBox` — the log tick of the atlas ROI close-up |
| `pilRoiPerSecondCheckBox` | per s | Pilatus > ROI close-up, after Log | gap | plot-options — the ROI close-up has no per-second tick |
| `pilRoiFitPushButton` | Fit | Pilatus > ROI close-up, after per s | gap | plot-options — the ROI close-up has no re-show button |
| `pilRoiCuesLabel` | off centre 30 % · clipped 2 % | Pilatus > ROI close-up | hosted | `reflectivity/reduce:atlasWidget.roiCues` — the ROI checks line of the atlas close-up |
| `pilHomePushButton` | Home | Pilatus (image toolbar) | gap | plot-options — no Home button on the frame views |
| `pilFitAllPushButton` | Fit all | Pilatus (image toolbar) | gap | plot-options — no Fit all button on the frame views |
| `pilSaveImagePushButton` | Save image… | Pilatus (image toolbar) | hosted | `expExportAction` — File › Export…'s Figures writes the figures of the page on show, a GID, GIXOS or GISAXS Raw page's frame among them (PNG, SVG, PDF) |
| `pilAutoScalePushButton` | Auto scale | Pilatus, after the Max field (the colour scale's row) | gap | plot-options — no colour-scale limits to reset |
| `pilFullScalePushButton` | Full scale | Pilatus, after Auto scale | gap | plot-options — no colour-scale limits to set to full range |
| `pilLogIntCheckBox` | Log Int | Pilatus | hosted | `reflRawLogCheckBox`, `gidRawLogCheckBox`, `gisaxsRawLogCheckBox`, `gixosRawLogCheckBox` — the log tick of each Raw data page |
| `pilPinholeCheckBox` | Pinhole | Pilatus | hosted | `gisaxsRawPinholeCheckBox`, `gisaxsReducePinholeCheckBox` — the GISAXS Pinhole distance ticks |
| `pilMoviePushButton` | Movie | Pilatus | hosted | `reflRawPlayPushButton`, `gidRawPlayPushButton` — Play on the Raw data pages |
| `pilViewComboBox` |  | Pilatus (movie bar under the image) | gap | plot-options — no tile layouts; one frame at a time |
| `pilMovieBackPushButton` | ◀ | Pilatus (movie bar under the image) | hosted | `reflRawPrevPushButton` — the previous-frame button of Reflectivity Raw data |
| `pilMoviePlayPushButton` | ▶ | Pilatus (movie bar under the image) | hosted | `reflRawPlayPushButton`, `gidRawPlayPushButton` — Play on the Raw data pages |
| `pilMovieForwardPushButton` | ▶\| | Pilatus (movie bar under the image) | hosted | `reflRawNextPushButton` — the next-frame button of Reflectivity Raw data |
| `pilMovieSlider` |  | Pilatus (movie bar under the image) | hosted | `reflRawFrameSlider`, `gidRawFrameSlider` — the frame sliders of the Raw data pages |
| `pilMovieCounterLabel` | 1 / 41 | Pilatus (movie bar under the image) | hosted | `reflectivity/raw:frameLabel` — the frame label next to the Reflectivity slider |
| `pilMovieSpeedComboBox` |  | Pilatus (movie bar under the image) | hosted | `reflRawFpsComboBox` — the frames-per-second box of Reflectivity Raw data |
| `pilMovieLoopCheckBox` | Loop | Pilatus (movie bar under the image) | gap | movie — Play always starts again from the first frame; there is no loop tick |
| `pilMovieInfoLabel` |  | Pilatus (movie bar under the image) | hosted | `reflRawInfoLabel`, `gidRawGeometryLabel` — the info line under the raw frame |
| `pilMinHorizontalSlider` | Min (%): | Pilatus | gap | plot-options — no colour-scale minimum |
| `pilMinLineEdit` |  | Pilatus | gap | plot-options — no colour-scale minimum |
| `pilMaxHorizontalSlider` | Max (%): | Pilatus | gap | plot-options — no colour-scale maximum |
| `pilMaxLineEdit` |  | Pilatus | gap | plot-options — no colour-scale maximum |
| `pilMergeSameQzCheckBox` | Merge Same Qzs | Pilatus | hosted | `reflReducePushButton` — Reduce always groups frames of the same Qz into one point |
| `pilLowQzCorCheckBox` | Low Qz Corr. | Pilatus | hosted | `reflLowQzCheckBox` — the low-Qz slit tick of Reduce & fit |
| `pilRefPushButton` | Reflectivity | Pilatus | old GUI only | opens the old Reflectivity tab with the selected frames |
| `pilRefPatchPushButton` | Ref Patch | Pilatus | hosted | `reflReducePushButton`, `reflMethodComboBox` — Reduce with the patch method choice |
| `pilHSlitLineEdit` | HSlits(Pixels): | Pilatus | hosted | `pilHSlitLineEdit` — GID › Map & cuts (classic) › Map: the old one, moved in with the Pilatus page |
| `gidComboBox` | GID | Pilatus | hosted | `gidReduceReducePushButton`, `gidReduceSavePushButton` — GID Reduce and Save; Form Factor and the Worksheet are not in it |
| `gisaxsComboBox` | GISAXS | Pilatus | hosted | `gisaxsReduceReducePushButton`, `gisaxsReduceSavePushButton` — GISAXS Reduce and Save |
| `pilBurnPushButton` | Burn Test | Pilatus | hosted | `reflBurnPushButton`, `gidDynamicsComboBox` — the burn test of Reflectivity and GID Dynamics pages |
| `pilGioxsPushButton` | GIOXS | Pilatus | hosted | `gixosReduceReducePushButton` — GIXOS Reduce makes the averaged profiles |
| `pilCutDirComboBox` |  | Pilatus | hosted | `reflRawCutAxisComboBox`, `gidRawCutAxisComboBox`, `gisaxsRawCutAxisComboBox` — the cut axis box of each Raw data page |
| `cutAxisComboBox` | x: as image | Pilatus, right of the cut direction | hosted | `cutAxisComboBox` — GID › Map & cuts (classic) › Map: the old one, moved in with the Pilatus page |
| `pilIntRangeLineEdit` | Int Range: min:max | Pilatus | hosted | `reflRawCutRangeLineEdit`, `gidRawCutRangeLineEdit`, `gisaxsRawCutRangeLineEdit` — the cut range box of each Raw data page |
| `pilLineAreaPushButton` | Line/Area Cuts | Pilatus | hosted | `pilLineAreaPushButton` — GID › Map & cuts (classic) › Map: the old one, moved in with the Pilatus page |
| `gidPatchPushButton` | GID Patch | Pilatus > bottom, after the GID drop-down | hosted | `gidReduceReducePushButton` — GID Reduce makes the patched map |
| `gidWorksheetPushButton` | Worksheet... | Pilatus > bottom, after GID Patch | hosted | `gidWorksheetPushButton` — GID › Map & cuts (classic) › Map: the old one, moved in with the Pilatus page |

## plot

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `tab_3` | Plot | Plot | gap | files — no page for plotting plain text files |
| `PlotMplWidget` |  | Plot | gap | files — no plot of plain text files |
| `plotAddFilePushButton` | Add Files | Plot | gap | files — no adding of text files |
| `plotRemoveFilePushButton` | Remove Files | Plot | gap | files — no removing of text files |
| `plotMoveUpPushButton` |  | Plot | gap | files — no file list to reorder |
| `plotMoveDownPushButton` |  | Plot | gap | files — no file list to reorder |
| `plotFileListWidget` |  | Plot | gap | files — no list of plotted text files |
| `plotRSPushButton` | Rescale | Plot | gap | plot-options — no Plot Scale (factor, offset) table |
| `plotPFPushButton` | Peak Fit | Plot | gap | peak-fit — no legacy Peak Fit panel |
| `graPushButton` | Gradient | Plot | gap | files — no derivative plot of text files |
| `savegraPushButton` | Export Gradient | Plot | to File › Export… | File › Export… has no write-out of a derivative |
| `plotSaveWorkbookPushButton` | Save | Plot, right of Export Gradient | gap | files — no Save of plotted text files into the workbook |
| `plotLogXCheckBox` | LogX | Plot | gap | plot-options — no log-x tick |
| `plotLogYCheckBox` | LogY | Plot | gap | plot-options — no log-y tick |
| `plotGridCheckBox` | Grid | Plot | gap | plot-options — no grid tick |
| `plotLegendCheckBox` | Legend | Plot | gap | plot-options — no legend tick |
| `plotLegendLocComboBox` |  | Plot | gap | plot-options — no legend position |
| `onedStyComboBox` | Style: | Plot | gap | plot-options — no symbol/line style choice |
| `onedLabelSizeSpinBox` | Label Size | Plot | gap | plot-options — no label font size |
| `onedTickSizeSpinBox` | Tick Size | Plot | gap | plot-options — no tick font size |

## plot2d

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `tab_4` | 2D_Plot | 2D_Plot | gap | files — no page for 2-D maps from text files |
| `twodPlotMplWidget` |  | 2D_Plot | gap | files — no 2-D map of a text file |
| `twodMinHorizontalSlider` | Min (%): | 2D_Plot | gap | plot-options — no colour-scale minimum |
| `twodMinLineEdit` |  | 2D_Plot | gap | plot-options — no colour-scale minimum |
| `twodMaxHorizontalSlider` | Max (%): | 2D_Plot | gap | plot-options — no colour-scale maximum |
| `twodMaxLineEdit` |  | 2D_Plot | gap | plot-options — no colour-scale maximum |
| `twodPlotAddFilePushButton` | Add Files | 2D_Plot | gap | files — no adding of 2-D text files |
| `twodPlotRemoveFilePushButton` | Remove Files | 2D_Plot | gap | files — no removing of 2-D text files |
| `twodPlotFileListWidget` |  | 2D_Plot | gap | files — no list of 2-D text files |
| `twodLogIntCheckBox` | Log Int | 2D_Plot | gap | plot-options — no log colour scale tick |
| `twodColBarCheckBox` | Show Color Bar | 2D_Plot | gap | plot-options — no colour bar tick |
| `twodCMapComboBox` | CMap: | 2D_Plot | gap | plot-options — no colour map choice |
| `twodLabelSizeSpinBox` | Label Size | 2D_Plot | gap | plot-options — no label font size |
| `twodTickSizeSpinBox` | Tick Size | 2D_Plot | gap | plot-options — no tick font size |
| `twodDenFacSpinBox` | Point Density Factor: | 2D_Plot | gap | plot-options — no point density factor |
| `twodIntPolComboBox` | Image Interpolation: | 2D_Plot | gap | plot-options — no image interpolation choice |
| `twodUpdatePlotPushButton` | Updata Interpolation | 2D_Plot | gap | plot-options — no interpolation update button |

## reflectivity

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `refTab` | Reflectivity | Reflectivity | hosted | `reflReducePage` — Reflectivity > Reduce & fit shows the curve, its atlas, Save and Export |
| `refQzListWidget` |  | Reflectivity > top | gap | roi-manual — no list of the Qz groups to pick one and analyse by hand; the atlas and joins table show the points |
| `refSlitLineEdit` | Slit(H,V): | Reflectivity > top | hosted | `reflSlitLineEdit` — the Slit box of Reflectivity > Reduce & fit |
| `refBGDirComboBox` | BG Dir: | Reflectivity > top | hosted | `reflDirectionComboBox` — the background direction of Reduce & fit |
| `refCenCheckBox` | Cen(H,V) | Reflectivity > top | gap | roi-manual — no typed ROI centre; the layout always uses the expected beam position |
| `refCenLineEdit` |  | Reflectivity > top | gap | roi-manual — no typed ROI centre; the layout always uses the expected beam position |
| `refBGOffLineEdit` | BG Offset (degree): | Reflectivity > top | hosted | `reflBgOffsetSpinBox` — the background offset (degrees) of Reduce & fit |
| `refSeaWinLineEdit` | Search Win: | Reflectivity > top | gap | roi-manual — no search-window setting for the peak centre |
| `refBPCFacLineEdit` | Bad Pixel Correction fac: 10 | Reflectivity > top | gap | bad-pixels — the ROI bad-pixel factor is fixed at 10 in the layout, not typed |
| `refBPCCheckBox` | on | Reflectivity > top, after Bad Pixel Correction fac | hosted | `reflRoiBadPixelCheckBox` — the ROI bad-pixel pass tick of Reduce & fit (factor 10) |
| `refAnalyzePushButton` | Analyze | Reflectivity > top | gap | roi-manual — no analyse-one-Qz-by-hand step; Reduce does every point |
| `refAcceptPushButton` | Accept | Reflectivity > top | gap | roi-manual — no accept of a single hand-analysed point |
| `refAnalyzeAllPushButton` | Analyze All | Reflectivity > top | hosted | `reflReducePushButton` — Reduce analyses every Qz of the series in one go |
| `refADDataPlotWidget` |  | Reflectivity > top | hosted | `reflAtlasRoiImage`, `reflAtlasRoiCanvas` — the ROI close-up of a clicked atlas point |
| `refRoiLogCheckBox` | Log | Reflectivity > ROI close-up | hosted | `reflAtlasRoiLogCheckBox` — the log tick of the atlas ROI close-up |
| `refRoiPerSecondCheckBox` | per s | Reflectivity > ROI close-up, after Log | gap | plot-options — the ROI close-up has no per-second tick |
| `refRoiFitPushButton` | Fit | Reflectivity > ROI close-up, after per s | gap | plot-options — the ROI close-up has no Fit (re-show region) button; zoom by wheel only |
| `refRoiCuesLabel` | off centre 30 % · clipped 2 % | Reflectivity > ROI close-up | hosted | `reflectivity/reduce:atlasWidget.roiCues` — the ROI checks line under the atlas close-up |
| `refBadPixListWidget` | Bad Pixels: | Reflectivity > top | gap | bad-pixels — no list of the bad pixels corrected in each signal box |
| `refQLineEdit` | Q: | Reflectivity > middle | hosted | `reflAtlasPointLabel` — the clicked atlas point shows its Qz |
| `refRLineEdit` | R: | Reflectivity > middle | hosted | `reflAtlasPointLabel` — the clicked atlas point shows its R |
| `refRErrLineEdit` | R_Err: | Reflectivity > middle | hosted | `reflAtlasPointLabel` — the clicked atlas point shows its error |
| `refPerRErrLineEdit` | %R_Err: | Reflectivity > middle | hosted | `reflAtlasPointLabel` — the clicked atlas point shows its error in percent |
| `refComLineEdit` | Comments: | Reflectivity > middle | gap | roi-manual — no comment stored with an accepted point |
| `reflectivityDataLabel` | Reflectivity Data: | Reflectivity > bottom | hosted | `reflAtlasWidget` — a title only; the atlas and joins table carry the data |
| `refNormFacCheckBox` | Norm Factor | Reflectivity > bottom | hosted | `reflNormCheckBox` — the divide-by tick of Reduce & fit |
| `refNormLineEdit` |  | Reflectivity > bottom | hosted | `reflNormSpinBox` — the divide-by factor of Reduce & fit |
| `refDelPushButton` | Delete | Reflectivity > bottom | hosted | `reflJoinTree`, `reflDropEffectLabel` — points are dropped per join in Patching's list (Apply) |
| `refDataTabWidget` | Ref \| Norm Ref | Reflectivity > bottom | gap | roi-manual — no Ref / Norm Ref point lists |
| `refDataListWidget` | Ref | Reflectivity > bottom > Ref | gap | roi-manual — no list of the raw curve points |
| `refNormRefListWidget` | Norm Ref | Reflectivity > bottom > Norm Ref | gap | roi-manual — no list of the normalised curve points |
| `refRefDataPlotwidget` |  | Reflectivity > bottom | hosted | `reflAtlasCanvas` — the atlas draws R or R/RF against Qz |
| `refProvenanceLabel` | joint patch · legacy errors · calibrated foils · scans 6, 7, 8, 9 · 2 points dropped · saved v3 | Reflectivity > under the result plot | hosted | `reflProvenanceLabel` — the provenance line under the atlas |
| `refExportPushButton` | Export | Reflectivity > bottom | hosted | `expExportAction` — File › Export… writes Reflectivity's run on show (_ref.txt, _rrf.txt, the covariance) and its saved results |
| `refCovarianceCheckBox` | + covariance | Reflectivity > bottom, after Save | hosted | `expExportAction` — File › Export…'s + covariance tick; a run on show always gets its sidecars |
| `refOrsoCheckBox` | + ORSO | Reflectivity > bottom, after + covariance | hosted | `expExportAction` — File › Export…'s .ort (ORSO) tick, for saved reflectivities |
| `refLegacyCheckBox` | + legacy | Reflectivity > bottom, after + ORSO | to File › Export… | File › Export… writes no legacy-method files (_ref_legacy.txt, _rrf_legacy.txt) |
| `refSaveWorkbookPushButton` | Save | Reflectivity > bottom | hosted | `reflSavePushButton` — Save into the workbook on Reduce & fit |
| `refQcLineEdit` | Qc: | Reflectivity > bottom | hosted | `reflQcSpinBox` — the Qc box of Reduce & fit |
| `refQoffLineEdit` | Qoff: | Reflectivity > bottom | hosted | `reflQoffSpinBox` — the Qoff box of Reduce & fit |
| `refQcSubphaseToolButton` | Subphase | Reflectivity > bottom, right of Qc | gap | subphase — no subphase menu that sets Qc |
| `refQoffModeComboBox` | Qres and Qoff joint fit / Edge fit, sharp / Roughness / Edge fit + SPEC file (not yet) / Manual | Reflectivity > bottom, right of Qoff | hosted | `reflQoffModeComboBox` — the way Qoff is set by itself, right of the Qoff box of Reduce & fit (#864; the old GUI's preference) |
| `refSigmaQLabel` | σQ – | Reflectivity > bottom, right of the Qoff way | hosted | `reflSigmaQLabel`, `reflAtlasLayersToolButton` — sigma Q of the curve and the run's median beside the way; the atlas Edge inset layer shows the fit too |
| `refRRFCheckBox` | R/RF | Reflectivity > bottom | hosted | `reflAtlasRrfCheckBox` — the R/R_F tick of the atlas |
| `refRrfResolutionCheckBox` | R_F with resolution | Reflectivity > bottom, right of R/RF | hosted | `reflRrfResolutionCheckBox` — R_F with resolution, right of sigma Q on Reduce & fit (#864; the old GUI's preference) |
| `refLogYCheckBox` | LogY | Reflectivity > bottom | gap | plot-options — no log-y tick on the atlas curve |
| `refQzSqrCheckBox` | Qz^2 | Reflectivity > bottom | gap | plot-options — no Qz-squared axis choice |
| `refLegendCheckBox` | Legend | Reflectivity > bottom | gap | plot-options — no legend tick on the atlas |
| `refLegendLocComboBox` |  | Reflectivity > bottom | gap | plot-options — no legend position choice |
| `refAddFilePushButton` | Add Files | Reflectivity > bottom > files | gap | files — no overlay of reflectivity files from disk |
| `refRemoveFilePushButton` | Remove Files | Reflectivity > bottom > files | gap | files — no overlay of reflectivity files from disk |
| `refRefFileListWidget` |  | Reflectivity > bottom > files | gap | files — no overlay of reflectivity files from disk |

## specplot

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `specPlotTab` | SpecPlot | SpecPlot | hosted | `alignRawPage` — Alignment > Raw data plots chosen columns of chosen scans |
| `spXComboBox` | X: | SpecPlot | hosted | `alignXComboBox` — the x column box of Alignment |
| `spYComboBox` | Y1: | SpecPlot | hosted | `alignYComboBox` — the y column box of Alignment |
| `spY2ComboBox` | Y2: | SpecPlot | gap | scan-plot — no second y column |
| `spNCheckBox` | Normalize by | SpecPlot | hosted | `normBadgeMenu`, `alignDivideLabel` — the norm badge's drop-down sets what Alignment's curves divide y by, which its Columns box names (#921) |
| `spNComboBox` |  | SpecPlot, after Normalize by | hosted | `normBadgeMenu` — the norm badge's drop-down: the divisor, Alignment's curves too |
| `spPerSecondCheckBox` | per s | SpecPlot, after the source | gap | scan-plot — no counts-per-second tick |
| `specPlotMplWidget` |  | SpecPlot | hosted | `alignRawPage` — the plot of the Alignment Raw data page |
| `spLogXCheckBox` | LogX | SpecPlot | gap | plot-options — no log-x tick |
| `spLogYCheckBox` | LogY | SpecPlot | hosted | `alignLogCheckBox` — the log y tick of Alignment |
| `spGridCheckBox` | Grid | SpecPlot | gap | plot-options — no grid tick |
| `spLegendCheckBox` | Legend | SpecPlot | gap | plot-options — no legend tick |
| `spPointLabelsCheckBox` | Point # | SpecPlot | gap | scan-plot — no point number labels |
| `spLegendLocComboBox` |  | SpecPlot | gap | plot-options — no legend position |
| `spExportPushButton` | Export | SpecPlot | to File › Export… | one text file per raw scan: the layout has no scan export |
| `specSaveWorkbookPushButton` | Save | SpecPlot | gap | scan-plot — no Save of the plotted scan curves into the workbook from Raw data |

## timeline

| control | label | old place | status | layout home or note |
|---|---|---|---|---|
| `timelineTab` | Timeline | Main window tabs, last | hosted | `expSessionTimeline` — the Session page embeds the old Timeline tab |
| `timelineView` |  | Timeline | hosted | `expSessionTimeline` — the lanes inside the Session page Timeline |
| `timelineFitPushButton` | Fit all | Timeline > top | hosted | `expSessionTimeline` — Fit all inside the Session page Timeline |
| `timelineDoseCheckBox` | Dose | Timeline > top, right of Fit all | hosted | `expSessionTimeline` — the Dose tick inside the Session page Timeline |
| `timelineEnvComboBox` | Environment: none \| <column> | Timeline > top, right of Dose | hosted | `expSessionTimeline` — the Environment box inside the Session page Timeline |
| `timelineInfoLabel` | 20260923: 15 scans, 09:32 to 11:23, 1 set sh 0 (new sample?) | Timeline > top | hosted | `expSessionTimeline` — the info line inside the Session page Timeline |
| `timelineCursorLabel` | Wed 23 Sep 2026 10:41:01 · S# 6 reflectivity | Timeline > top, right end | hosted | `expSessionTimeline` — the cursor readout inside the Session page Timeline |
| `timelineLegend` | ■ reflectivity  ■ GID  ■ sample height  ■ burn test  ■ other  paler: aborted | Timeline > under the top line | hosted | `expSessionTimeline` — the legend inside the Session page Timeline |
