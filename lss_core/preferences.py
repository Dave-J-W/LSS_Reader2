"""User preferences of the window, kept between sessions.

A small JSON file: ``$LSS_READER_PREFS`` if set (the tests set it to a
temporary file), otherwise ``~/.lss_reader/preferences.json``. A key in
OPTIONAL has no default: it is kept once chosen. Unknown or
unreadable values fall back to the defaults; nothing here is needed by
scripts, which pass every choice explicitly.
"""
import json
import os

ENV = 'LSS_READER_PREFS'

DEFAULTS = {
    # absorbers: calibrated foils (lss_core.absorbers.Foils) where they apply
    'calibrated_foils': True,
    # Ref Patch: use the known absorber ratio instead of the fitted factor
    # when the fit's relative error is above the threshold (lss_core.reflectivity.patch_choice)
    'patch_auto_known_ratio': True,
    'patch_threshold_percent': 3.0,
    # Ref Patch, joint fit: combine the fitted factor with the calibrated foils' ratio at each join
    # (lss_core.reflectivity.foil_prior; owner, 2026-12-02, #395)
    'patch_foil_prior': True,
    # Ref Patch, joint fit: add the between-scan step error to each join's factor error
    # (patching.BETWEEN_SCANS_SPLIT, DATA_NEEDS 17c: by whether the sample moved; the script's
    # between_scans=True; #375). On by default since 2026-12-08 (owner, #520); off before
    'patch_between_scans': True,
    # Ref Patch: how the factor at a join is fitted, 'joint' (one curve through both
    # scans, lss_core.patching; default since 2026-11-22, the gauntlet) or 'legacy'
    'ref_patch_method': 'joint',
    # Ref Patch: the curve it gives (lss_core.experiment.REF_OUTPUTS; owner, 2026-12-02, #379, #341): 'stitched'
    # (every factor fitted, then the measured points merged where Qz coincide), 'points' (every point as
    # measured) or 'averaged' (the chain the patch steps through, as before 2026-12-03)
    'ref_patch_output': 'stitched',
    # Reflectivity tab: how Qoff is set by itself for each new Ref Patch result (#429; owner, 2026-12-03), and its
    # default since #864 (owner, 2026-12-21: "get q offset as best as we can, along with the resolution of q ... and
    # do these things without user input"): 'qres_qoff' (the Qres and Qoff joint fit: Qoff and the Qz resolution
    # fitted together at the edge, lss_core.fresnel.propose_qoff(method='qres_qoff'); the sharp edge fit where it
    # finds no width), 'edge' (the sharp
    # edge fit), 'smooth' (the roughness), 'informed' (an edge fit helped by the SPEC file: not yet, the sharp edge
    # fit is used) or 'manual' (nothing set by itself). Until #864 the key was 'ref_qoff_mode' (load() carries over
    # a choice other than its default)
    'ref_qoff_method': 'qres_qoff',
    # R/R_F divided by R_F smeared by the fitted Qz resolution, with the subphase's absorption (#864; owner,
    # 2026-12-21: "Make fresnel normalization with resolution an option, off by default"); off: the sharp R_F
    'rrf_resolution': False,
    # budget errors: a reflectivity point whose background boxes hold fewer than this many counts each on average
    # gets one count more in each box's counting error (#448, lss_core.errors.LOW_BACKGROUND; owner, 2026-12-04:
    # "3 counts inclusive (actually something like 3.5?)"); 0 turns it off
    'ref_low_background': 3.5,
    # Live ticked when a SPEC file opens (#434; owner, 2026-12-03); a click on Live sets it, so a user who unticks
    # it opens the next file without it
    'live_on_open': True,
    # maps on screen and in saved figures (#415; owner, 2026-12-03: display faster, save with the accurate
    # processing): 'fast' (nearest) or 'smooth' (bicubic); saved figures also 'as_shown'
    'map_display': 'fast',
    'map_export': 'smooth',
    # the line weight of the 1D plots (lss_core.plotstyle; owner, 2026-12-09): '1.6', '2.0', '2.5' or '3.0'
    'plot_line_weight': '2.0',
    # multi-element fluorescence detector: elements to sum (empty: all). EXAFS sums
    # all seven; XFNTR uses the central one (owner, 2026-11-19)
    'mca_channels': [],
    # per-element MCA fits (#570): the selector, the view switches and Fit lines per element, the fit code's method
    # (lss_core.fitcore.elements); on by default since it passed the test on the owner's real seven-element runs
    # (owner, 2026-12-10: "Turn it on, but do the individual fits after the sum and sum fit results plotting")
    'mca_elements': True,
    # fitting (lss_core.fitcore.peaks.FitOptions as a dict; owner, 2026-11-21: "save all the fitting
    # preferences in the config"): line cuts, and MCA lines (Rayleigh spill-over: quadratic)
    'peak_fit': {},
    'mca_fit': {'background': 'quadratic', 'n_peaks': 1},
    # the per-SPEC workbook (lss_core.workbook): ask for a note on every Save
    'save_asks_note': True,
    # save every finished reduction into the workbook (owner, 2026-11-22)
    'auto_save': True,
    'restore_workbook_settings': True,  # #145 (owner, 2026-11-27): reopening a file applies its workbook's settings
    'export_orso': True,                # F25, #148 (owner, 2026-11-27): Export writes <name>.ort too
    'orso_owner_name': '', 'orso_owner_affiliation': '',   # the ORSO header's owner, typed in Preferences
    # live updates: seconds between looks at the SPEC file (owner, 2026-11-22)
    'live_interval_s': 5.0,
    # burn tests (lss_core.burn, lss_core.trends): models compared, estimator, time axis,
    # the change that matters (%), automatic peak
    'burn': {},
    # the monitor rule for every technique (#601, lss_core.monitordoubt.Settings: 'level' 0-3, 'tests' used, and the
    # thresholds by name); {} is the defaults, level 1 (owner, 2026-12-15, menu; level 2 from 2026-12-12: "level 2
    # as default, with global preference settable (thresholds, thresholds used)"). Passed to every reduction as
    # monitor_doubt=
    'monitor_doubt': {},
    # the scan list: clicking a scan selects its whole series (owner, 2026-11-21)
    'select_whole_series': True,
    # detector frames are shown, cut and summed per Monc (owner, 2026-11-23). "Sum All":
    # counts and monitors summed, then normalised once, ΣN/ΣM (F91); True: the legacy mean
    # of the normalised frames. GISAXS: True shows the legacy raw counts (their mean when summed)
    'sum_all_legacy_average': False,
    'gisaxs_raw_counts': False,
    # PILATUS3 frames: True gives the values as camserver stored them; False (default since 2026-12-03, #390)
    # applies the camserver flat field exactly (lss_core.images.FLAT_FIELD_EXACT, pilatus3.exact_flat_field)
    'pilatus_ff_legacy': False,
    # Ref Patch: a point whose box holds a saturated PILATUS3 pixel is a lower bound and is left out (#388,
    # since 2026-12-03); True keeps it
    'ref_keep_saturated': False,
    # Ref Patch, identical scans: repeats merged by counts and monitors, ΣN/ΣM (F81); True:
    # the legacy mean of the normalised repeats
    'repeats_legacy_average': False,
    # MCA "Fit lines": True fits each spectrum's heights by Poisson maximum likelihood (F90 P1);
    # off by default until the owner's study (2026-11-24): least squares weighted by the data's σ
    'mca_fit_data_weights': False,      # Fit lines: least squares weighted by the data (legacy); off: Poisson (F90 P1, 2026-11-24)
    # MCA "Fit lines" options of the reader's fit, the default (F90 P2, P3; F110 as revised by the
    # owner, 2026-11-26): the Si escapes stripped. 'width' (#344, the core's default of #334): 'auto' (the detector's
    # resolution for one spectrum, the sum's width for a series), 'detector' or 'sum'; options kept before #344 hold
    # 'detector_width' instead (True reads as 'detector', False as 'auto'). The Fit options dialog adds
    # 'noise_set': True once the user has changed the noise (the fit chosen from the conditions uses a width from
    # the detector only then); absent, it was never set
    'mca_line_options': {'width': 'auto', 'noise_kev': 0.12, 'strip_escape': True},
    # ngui: a second window sketching the proposed layout (non-functional prototype, F82;
    # docs/gui/prototype.md); off by default (owner, 2026-11-23)
    'ngui': False,
    # the bottom panes the user showed from the View menu (D59: all hidden by default, owner 2026-11-23)
    'panes_shown': [],
    # status-bar state badges (F85, owner 2026-11-23): 'on', 'when_not_default' or 'off'
    'state_badges': 'on',
    # Reduction options (F86, owner 2026-11-23): legacy paths, off by default
    'mca_fit_legacy': False,
    # Fit lines: PyMca (SNIP 0.15 keV, the main line's area; #352) beside the reader's fit (the owner, 2026-11-29,
    # #144: "as an option only")
    'mca_pymca_beside': False,
    # its fit: the series step (default, owner 2026-11-29 after #251), or each spectrum alone when this is on
    'mca_pymca_each': False,
    # Fit lines: the method chosen from the recognised conditions by the fit bench's rule table (fitbench phase 6;
    # fluorescence.fit_line_series_recommended), the reader's fit as set where it cannot be run. Off by default: on for
    # a few hours of 2026-12-06 (#485), then off again the same day (the owner, after #484's comparison: "use plain fit
    # as default so we can get on with it"; its 10 keV series need tuning, #488). Its table is the synced fitcore's
    'mca_fit_recommended': False,
    'burn_legacy_tab': False,
    # the Pilatus frames display (F88, owner 2026-11-23, Q9): colour map, aspect, Axes, log per kind of
    # frame, typed limits per kind, the zoom and the Home zoom, and (F69) the movie's view, speed and
    # loop. Kept between sessions; reset when another SPEC file is opened ('spec' says which file)
    'pil_display': {},
    # residual panels above the plots that show a fit (F74, owner 2026-11-22: hidden by default)
    'fit_residuals': False,
    # the plot options of each tab (F112, owner 2026-11-26): {tab: {font, major, minor, direction, mirror, grid}};
    # a tab not here draws its plots as the reader draws them
    'plot_options': {},
    # the folder the last reflectivity Export went to, proposed for the next one (F105, Q-REF-6: straight into
    # XModFit's working folder); '' until the first Export
    'export_folder': '',
    # File > Export all... (#287): the formats ticked last (lss_core.export.FORMATS)
    'export_all_formats': ['ref', 'rrf', 'txt'],
    # the MCA tab (owner, 2026-12-01): the Range field (min:max), one for every SPEC file, and the split between the
    # spectra and their integrals (the splitter's two sizes; [] until it is dragged)
    'mca_range': '0:100000',          # eV: the whole spectrum (1:1000 was the whole of a keV axis)
    'mca_split': [],
    # the sizes of the tabs' other splitters (#585, owner 2026-12-11): {splitter's name: [sizes]}; a splitter not here,
    # or kept with a size missing or 0, starts at its default
    'splitter_sizes': {},
    # many small fits on worker processes started with the program (#424, lss_core.procpool): the burn test's
    # frames, the σ_Q bootstrap (#411); their number: $LSS_READER_PROCESSES, else the CPUs less one, at most 4
    'worker_processes': True,
    # the Timeline tab's Dose box (F107, Q-TL-7): the sx line coloured by the dose received; off by default
    'timeline_dose': False,
    # the burn options were changed since 2026-11-28 (#143): a saved 'stretched' is then the user's choice, not the
    # old default (MainWindow.burnOptions); False until a burn option is first changed (burnOptionsChanged)
    'burn_estimator_2026_11_28': False,
    # GID: a patchable series selected starts its patch in the background (gidbackground; docs/manual/06_gid.md);
    # no control: False here turns it off
    'gid_background_patch': True,
    # Reflectivity Export, "+ legacy": also the _ref_legacy.txt and _rrf_legacy.txt files (#372; owner, 2026-12-07:
    # a tick box, off by default)
    'export_legacy': False,
    # ('expgui_scan_selector', the every-scan list of the Input boxes, #595, went with them: the owner, 2026-12-23,
    # "Dock only, wider". A file that holds it still loads: keys not here are passed over.)
    # Experiment layout: the Data dock shows the series routed by experiment instead of the old GUI's scan list (the
    # owner, 2026-12-23: the old sequential list is preferred for now, the series selector an option beside it)
    'expgui_series_selector': False,
    # the window a start opens (the flip, the owner 2026-12-23; 2026-12-24): 'layout', the Experiment layout, or
    # 'old', the old GUI; any other value is 'layout' (LSS_Reader.start_window; --old-gui overrides it once)
    'start_window': 'layout',
}

# Preferences with no default: absent until the user chooses, because a choice of '' differs from no choice.
# key -> the type a stored value must have to be kept
OPTIONAL = {
    # the Timeline tab's environment column (#477; mainwindow.timelineWork): absent, the file's first environment-like
    # column is drawn; '' the user chose "Environment: none"; a name, that column
    'timeline_env': str,
    # Tools > Studies…: the clone of the private repository LSS_Reader2-private chosen in the Studies window (owner,
    # 2026-12-08; lss_toolbox.studies.find_private); absent, the clone is looked for beside the reader and where
    # clones usually go
    'private_studies_dir': str,
    # the MCA fit window's preset: a full preset dict (lss_core.mcapresets), absent until chosen (#636)
    'mca_preset': dict,
    # the user's own MCA fit presets: name -> full preset dict (lss_core.mcapresets.save_user), absent until one is
    # saved (#636)
    'mca_presets': dict,
    # the Experiment layout's monitor model, one for every experiment (the owner, 2026-12-23, mockup e2): the kind and
    # the fields it uses (expgui.errors.monitor_value); absent, lss_core.errors.MonitorModel()
    'exp_monitor_model': dict,
    # the Experiment layout's global normalisation, what every experiment divides by and its absorbers (#921, #918;
    # the owner, 2026-12-26: "Remember between sessions"): by, gain, gain_monp, absorbers (expgui.divide; the first
    # build's gid_absorbers is read as absorbers); absent, the default (Monc with its gain, the absorbers out)
    'exp_normalisation': dict,
    # the burn test's scatter against counting (#716; mainwindow.plotBurnScatter): the quantity the Trends tab's lower
    # panel shows, absent until chosen under "Scatter of" (then the intensity, or the burn's first quantity)
    'burn_scatter_quantity': str,
    # the MCA's own monitor rule (#738, the MCA tab's Data strip; the owner's spec of 2026-12-17): its level, 0-3,
    # for Sum All and Fit lines; absent, the MCA follows 'monitor_doubt' (monitor_doubt_mca)
    'monitor_doubt_mca': int,
    # the MCA Fit check's panels, 1, 2 or 4 (#738 Task 7b; views.fitpreviews.McaCheckPanels): a view setting, absent
    # until chosen (1: the Fit check alone)
    'mca_check_panels': int,
}


def path():
    return os.environ.get(ENV) or os.path.join(os.path.expanduser('~'), '.lss_reader', 'preferences.json')


def load():
    prefs = dict(DEFAULTS)
    try:
        with open(path()) as f:
            stored = json.load(f)
    except (OSError, ValueError):
        return prefs
    # #864: 'ref_qoff_mode' became 'ref_qoff_method' with a new default. The old key held its default 'edge' in every
    # file (save writes every key), so only a choice away from it is carried over
    if 'ref_qoff_method' not in stored and stored.get('ref_qoff_mode') in ('smooth', 'informed', 'manual'):
        stored = dict(stored, ref_qoff_method=stored['ref_qoff_mode'])
    for k, v in stored.items():
        if k in DEFAULTS and type(v) is type(DEFAULTS[k]) or (k in DEFAULTS and isinstance(DEFAULTS[k], float)
                                                               and isinstance(v, int) and not isinstance(v, bool)):
            prefs[k] = type(DEFAULTS[k])(v)
        elif k in OPTIONAL and type(v) is OPTIONAL[k]:
            prefs[k] = v
    return prefs


def monitor_doubt(prefs=None):
    """The monitor rule's settings as the window and the Experiment layout pass them to every reduction and write
    them into its recipe (#621, the rule of #601): the preference 'monitor_doubt' (``prefs``: the whole
    preferences, or None to read them) resolved in full, ``lss_core.monitordoubt.Settings.as_dict()``: the level,
    the tests used and every threshold at today's values (the preference ``{}``: the defaults, level 1). A recipe
    names them all, so that a later change of a default cannot change how a saved result remakes. A recipe written
    before #621 has no ``monitor_doubt=`` and is remade without the rule, as it was made."""
    from . import monitordoubt as md
    p = load() if prefs is None else prefs
    return md.Settings.from_prefs(p.get('monitor_doubt') or {}).as_dict()


def monitor_doubt_mca(prefs=None):
    """The monitor rule's settings for the MCA tab's Sum All and Fit lines (#738, its Data strip): those of
    ``monitor_doubt``, with the level of the preference 'monitor_doubt_mca' where it holds one (0-3; absent or out of
    range, the level of 'monitor_doubt'). The tests used and the thresholds stay the window's, for every technique."""
    p = load() if prefs is None else prefs
    s = monitor_doubt(p)
    lvl = p.get('monitor_doubt_mca')
    if isinstance(lvl, int) and not isinstance(lvl, bool) and 0 <= lvl <= 3:
        s['level'] = lvl
    return s


def save(prefs):
    """Write ``prefs``; returns the error text, or None."""
    p = path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as f:
            json.dump({k: prefs[k] for k in list(DEFAULTS) + list(OPTIONAL) if k in prefs}, f, indent=1)
    except OSError as e:
        return str(e)
    return None
