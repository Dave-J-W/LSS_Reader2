"""The Tools menu: built from the catalogue, so a new item appears in the
menu, in the window and in docs/TOOLS.md at once.

``install(main_window, spec_file=..., open_spec=..., notify=...)`` adds a
Tools menu before Help (or at the end of the menu bar): "All tools…" opens
the Tools window at its overview; "Studies…" opens the Studies window
(``studyview``: the public studies and, once downloaded, the private
repository's); then one submenu per category with one action per item, each
opening the window at that item's page. Each window is made when first asked
for and kept (one per main window).
"""
from PyQt5 import QtWidgets

from . import catalog

STUDIES_TIP = 'Opens the Studies window: the results and figures of the public studies and of the private repository.'
STUDIES_KEY = 'tools.studies'

# The menu's short tooltips, by item id (one sentence or less each). What an item demonstrates (``Tool.demonstrates``,
# also the Tools window's page and docs/TOOLS.md) is the explanation: the Addendum's entry 'tools.<id with hyphens>'
# holds it, and tests/test_addendum_tools.py keeps the two in step. An item without a line here keeps its
# ``demonstrates`` as its tooltip (it is short already).
SHORT = {
    # Burn tests
    'patch_demo_burn_survey': 'Runs every burn estimator over many noise replicates of a synthetic burn and reports bias and scatter.',
    'burn_figures': "Draws the Trends tab's burn plots of NX scans 14 and 15 for the template and moments estimators.",
    'reciprocity_study': 'Tests on synthetic burns and NX burns 14 and 15 how often the dose-or-time test calls the truth right.',
    'reciprocity_walkthrough': 'Walks the dose-or-time verdict through from the frames to the verdict, on public data.',
    'reciprocity_real': 'Applies the dose-or-time test to the public, anonymised rates of 19 real burn series.',
    'burn_shoulder_study': 'Tests which burn estimator reads the truth for a peak on a shoulder, on synthetic burns and NX burns 14 and 15.',
    'burn_shoulder_walkthrough': 'Walks a GID burn through from the frames to the verdict, split or not, on NX school burn 15.',
    'burn_dose_figure': 'Plots NX burn scans 14 and 15 against clock time and against dose, to tell damage from a changing sample.',
    'burn_faint': "Tests on synthetic frames whether a burn's stretched reading of a faint frame is honest.",
    # Reflectivity patching
    'qoff_walkthrough': 'Walks the Qz offset through from the raw frames of NX scans 6-9 to the judgment.',
    'patch_demo': 'Opens a window that tries every patching method on synthetic reflectivity scans with a known truth.',
    'patch_demo_survey': "Runs every patching method over many noise replicates of the demonstrator's scans and reports bias and pulls.",
    'ref_patch_gauntlet': 'Judges every patching method on many synthetic reflectivity replicates under many conditions.',
    'ref_patch_biased_joins': "Redraws and refits the gauntlet's five biased joins to show why they are biased.",
    'coincidence_synth': 'Tests on synthetic scans whether a join needs coincident Qz points, for every patching method.',
    'qoff_study': "Tests the Qoff and Qc proposer against a known angle offset on synthetic reflectivity and on the NX school scans.",
    'qoff_resolution_study': 'Tests a joint fit of Qoff and the Qz resolution at the critical edge on synthetic edges and the NX school edge.',
    'qoff_resolution_survey': 'Fits Qoff and the Qz resolution together on every edge scan of a SPEC file, one CSV row per scan.',
    'excess_remedy_study': "Tests remedies for the join's error budget (scale, X, robust weights, clipping) against synthetic truths with excess scatter.",
    'roi_bad_pixel_study': 'Tests a bad-pixel pass on the reflectivity ROI with synthetic frames of known truth and the NX school frames.',
    'guard_error_walkthrough': 'Walks through why join error bars are too small, from two scans to the verdict.',
    'excess_scatter': 'Tests the estimators of scatter beyond counting statistics on synthetic reflectivity with a known excess.',
    'within_scan_correlation': 'Tests what 6-point differences can show of correlated error within a scan, on synthetic series.',
    'excess_setup_height': "Compares the within-scan excess with the setup and the sample height, from the committed tables.",
    'excess_by_cycle': 'Groups the within-scan excess and the time noise by facility run cycle, from the committed tables.',
    'excess_scatter_walkthrough': 'Walks the excess-scatter study through from one scan to the verdict.',
    'excess_scatter_released': 'Shows the excess-scatter study on real released runs that anyone can rerun.',
    'pilatus1m_reflection': 'Reduces every frame of 1M reflectivity scans and tables where the specular spot lands.',
    'ref_low_counts': "Tests which error model keeps a faint reflectivity point's error bar honest at each background.",
    'ref_low_counts_real': 'Checks on private real runs whether faint reflectivity points sit on a high background.',
    'guard_error_study': "Shows why join error bars are too small on real data, with synthetic joins and the NX school split.",
    'ref_guard_study': "Tests how strict the joint fit's guard should be, on six joins and the NX school joins.",
    'ref_patch_survey': "Runs every patching method at every join of a SPEC file's reflectivity series.",
    'covariance_pulls': 'Tests downstream fits of synthetic scans with and without the covariance of the patch.',
    'compare_methods': 'Writes old and new methods side by side on the same data, as CSV files with a manifest.',
    'absorber_transmission': 'Prints what the absorber setting lets through at an energy, with its Al thickness and error.',
    'reductus_compare': "Compares NIST's reductus with the reader, point by point, on NX scans 6-9.",
    'foil_fit_from_joins': "Fits the six binary foil thicknesses to the owner's measured joins and lists each join's residual.",
    'qoff_edge_explainer': 'Draws one calculated figure of the pieces behind the Qoff and resolution studies.',
    'beam_size_vs_resolution_synthetic': 'Draws, with no data, what the beam size and the Qz resolution mean and how a change would show.',
    'focus_cases_resolution': 'Shows, from the pooled beam widths, how much of the edge width the beam explains for each focus case.',
    'edge_sampling_study': 'Tests on synthetic edges whether the critical edge should be scanned in finer Qz steps.',
    'error_contributions_real': "Shows the split of each point's error on four released real reflectivity series.",
    'join_miss_explainer': 'Explains in two figures what a join that misses is, same-absorber joins first, then the foils.',
    'between_scans_example': "Draws the covariance example of the error window's Between scans tab on a synthetic four-scan reflectivity.",
    'pilatus3_figures': "Draws the PILATUS3 200K study: linearity, autogain, the low-count flat field and the mask tiers.",
    # GID and pinhole geometry
    'gid_low_counts': "Tests a faint GID map cell's error bar and the sums of faint cells on synthetic pinhole maps.",
    'gid_defaults_483': "Compares five GID patches, the response and the S4-detector distance each way, against a known truth.",
    'gid_calibration_490': "Tests whether the calibrated S4-detector distance's stated error is honest under a narrow beam.",
    'gid_centres_498': "Tests how often the true rod centre lies within 2 sigma before and after the map's bin-centre fix.",
    'gid_shared_light_500': 'Compares one light per Qz level with one light for the whole set when patching GID.',
    'pinhole_figures': "Draws fifteen figures of the pinhole GID geometry from the reader's own code.",
    'gid_patching_diagrams': "Draws the manual's eight diagrams of GID patching.",
    'gid_stray_light': 'Plots the beta profiles of column bands to show light that cannot have come through the pinhole.',
    'single_frame_truth': 'Uses each unpatched frame as ground truth for the patched map and the S4-detector distance.',
    'gid_movie': 'Plays GID frames on one 2theta axis, with the zoom and colour scale fixed.',
    'gid_column_groups': 'Patches each Qz level from groups of detector columns and shows how the level join factor depends on them.',
    # Monitor, scans, SPEC files
    'monitor_noise_mc': 'Checks the propagated error of monitor-normalised counts by Monte Carlo against the derived formula.',
    'monitor_distribution': 'Shows how the frame-to-frame deviations of Monc are distributed, pooled over the sample SPEC files.',
    'fit_scan_survey': "Runs the SpecPlot's scan-shape fit on every scan and column of a SPEC file and writes a CSV.",
    'timeline_survey': 'Lists what a SPEC file holds for the timeline, from counts only, safe for private files.',
    # Fluorescence (MCA)
    'dynamics_survey': 'Finds the runs where GID and MCA scans alternate and writes their shape, MCA timing and dynamics.',
    'mca_fit_gauntlet': 'Judges fitted fluorescence lines against the window sum on synthetic MCA spectra with scatter, escape peaks and tails.',
    'mca_fit_demo': 'Shows the same synthetic Zn spectrum under 10, 11 and 12 keV beams, with the fit and its bias.',
    'mca_study': "Draws the figures of study B on how to measure an MCA line's intensity.",
    'mca_scatter': 'Fits real spectra of the scattered beam with the synthetic generator\'s own physics, from anonymised tables.',
    'run_width': "Measures Fit lines' detector width from the run's elastic peak and judges the sum-fit rule again with it.",
    'scatter_ladder': 'Measures on synthetic edge scans the scatter peak held under the line, rungs 4 and 5 of the line models.',
    'sum_fit_choice': "Measures which fit of a series' sum Fit lines uses, on synthetic series and the committed public blanks.",
    'width_pattern_fit': 'Tests whether a periodic pattern in the channel widths needs to change Fit lines.',
    'xrf_tables': 'Writes the line energies, intensities and Compton profiles from xraylib that the synthetic generator reads.',
    'xrf_shootout': "Compares the reader's line fits with PyMca, PyXRF, Larch and XeRay on synthetic spectra of known truth.",
    'exafs_batch': 'Fits every energy scan of a SPEC file as EXAFS and draws its reduced curves.',
    'fit_elements_scan': "Fits each element of the seven-element detector one by one at every point and compares the sum of its areas with Fit lines.",
    'family_lines_window': "Draws one real spectrum whose beta group sits just past the window, fitted by today's default and with the family's lines.",
    'width_law_singles': 'Tests on synthetic single spectra whether width law C reads a line closer to the truth than the width before it.',
    'xrf_blanks': 'Scores every shootout method on synthetic lines injected into the ten clean real scatter-only blanks.',
    'xrf_escape_limits': 'Tests Fit lines on real blanks with synthetic lines: the Si escape fitted or not, and the upper limit where no line is credible.',
    'xrf_models_scatter': 'Fits every committed blank with three scatter models and measures the misfit in the line boxes.',
    'xrf_models_compare': "Compares every method's bias on the model twins of the blanks with its bias on the real blanks.",
    'xrf_lineshape': 'Fits real fluorescence lines of both detectors with a ladder of shapes to ask whether a Gaussian is enough.',
    'xrf_scatter_energy': 'Tests ways to synthesise the excitation scatter at a beam energy with no data, leaving each energy out in turn.',
    'xrf_walkthrough': 'Walks an XRF test through from a raw blank spectrum to the verdict, on public data.',
    'xrf_walkthrough_models': 'Walks the question whether a model can replace the real scatter through on one public blank.',
    'xrf_models_figures': 'Draws the models study: scatter models on four public blanks, their misfit and the verdicts.',
    'xrf_shootout_figures': "Draws the shootout's scoreboard, bias, error-bar honesty, speed and the lines injected into real blanks and series.",
    # The reader's window and manual
    'expgui_screens': "Takes screenshots of the experiment-layout prototype's pages in both hierarchies.",
    # Synthetic data sets
    'synthetic_dataset': 'Writes a synthetic SPEC file with its frames or MCA files from a known truth and opens it in the reader.',
    # Made elsewhere (figures shown, not regenerated)
    'xrf_tune': 'Shows the shootout with each library at its best setting, chosen on a separate draw.',
    'xrf_blank_need': 'Shows where an XFNTR fit without a measured blank misses the curve\'s target sensitivity.',
    'xrf_exafs_range': 'Shows the usable k range of EXAFS in fluorescence and where the excitation scatter crosses Kbeta.',
    'xrf_surface_excess': 'Shows the XFNTR bulk calibration, the surface excess and its detection limit, from synthetic curves.',
    'xrf_real_series': 'Shows every shootout method on the 19 private burn series, against resampled twins of known answer.',
    'xrf_pathologies': 'Shows the shootout\'s bad fits and whether a misfit test catches them.',
    'xrf_replicates': "Shows replicates of four cases with every method's fit, the truth and the misses.",
    'absorber_answer_figures': "Shows figures of the owner's analysing repository: measured absorber steps, foil fits and anomalous joins.",
    'sh_beam_size': "Shows the beam's vertical profile at the sample from the sample-height scans (private data).",
    'gid_stray_light_private': 'Shows the light past S5 and beyond the footprint over many private GID sets.',
    'gid_method_survey_private': 'Shows the GID defaults judged on every private GID set.',
    'xr_excess_scatter': 'Shows the scatter beyond counting statistics in 384 real reflectivity series (private data).',
    'xr_burns': 'Shows the drift rate and the dose-or-time verdicts of 78 real reflectivity burns (private data).',
    'qz_resolution': 'Shows the critical edge\'s width in 378 real reflectivity scans at 10 keV (private data).',
    'focus_and_resolution': "Shows 285 real edges refitted with the beam's own core-and-tail resolution (private data).",
    'beam_size_vs_resolution': "Shows whether the beam's height at the sample is tied to the critical edge's width on real runs (private data).",
    'qoff_resolution_real': 'Shows the angle offset and the Qz resolution fitted together on real edges (private data).',
    'ref_patch_real': 'Shows the patching methods judged on 1832 real joins (private data).',
    'excess_remedy_real': 'Shows the join remedies tested on real split tests and foil joins (private data).',
    'within_scan_correlation_real': 'Shows the correlation of error within a scan on 384 real series (private data).',
    'real_blank_checks': 'Shows XRF fits on real blanks: the recommender, the reader, and their stated errors (private data).',
}


def key_of(item_id):
    """The Addendum key of a Tools item's menu entry."""
    return 'tools.' + item_id.replace('_', '-')


def _tip(action, short, key):
    """The action's short tooltip with its pointer (and the status-bar tip: the short text alone)."""
    try:
        from views import addendumtip
    except ImportError:                       # the toolbox run without the reader's views: the short text only
        action.setToolTip(short)
    else:
        addendumtip.tip(action, short, key)
    action.setStatusTip(short)


def fill(menu, open_item, open_studies=None):
    """Add "All tools…", "Studies…" (when ``open_studies`` is given) and the
    category submenus to ``menu``; each tool action calls
    ``open_item(item_id)`` (None for the overview). Returns {item id, 'all'
    or 'studies': QAction}."""
    actions = {}
    act = menu.addAction('All tools…')
    act.setObjectName('actionToolsWindow')
    act.setToolTip('Every demonstration and figure generator of the repository, run from its current code '
                   '(docs/TOOLS.md)')
    act.setStatusTip(act.toolTip())
    act.triggered.connect(lambda _=False: open_item(None))
    actions['all'] = act
    if open_studies is not None:
        act = menu.addAction('Studies…')
        act.setObjectName('actionStudiesWindow')
        _tip(act, STUDIES_TIP, STUDIES_KEY)
        act.triggered.connect(lambda _=False: open_studies())
        actions['studies'] = act
    menu.addSeparator()
    from . import packaged, sources
    for cat, name in catalog.CATEGORIES:
        members = [t for t in catalog.in_category(cat) if sources.offered(t, packaged())]
        if not members:
            continue
        sub = menu.addMenu(name)
        sub.setObjectName('menuTools_' + cat)
        sub.setToolTipsVisible(True)
        for t in members:
            a = sub.addAction(t.title + ('…' if t.kind != 'external' else ''))
            a.setObjectName('actionTool_' + t.id)
            if t.id in SHORT:
                _tip(a, SHORT[t.id], key_of(t.id))
            else:
                a.setToolTip(t.demonstrates)
                a.setStatusTip(t.demonstrates)
            a.triggered.connect(lambda _=False, i=t.id: open_item(i))
            actions[t.id] = a
    menu.setToolTipsVisible(True)
    return actions


def install(main_window, spec_file=None, open_spec=None, notify=None, before=None, choose=None):
    """Add the Tools menu to ``main_window``'s menu bar (before the menu
    ``before``, default the one titled Help). Returns the QMenu; the window,
    once opened, is ``main_window.toolsWindow``. ``choose(path)`` keeps the
    Studies window's chosen clone where the program keeps it (the Experiment
    layout: expgui.prefs.keep); without it, as ``open_studies`` says."""
    from . import window as tw
    bar = main_window.menuBar()
    menu = QtWidgets.QMenu('Tools', bar)
    menu.setObjectName('menuTools')
    host = tw.Host(spec_file=spec_file, open_spec=open_spec, notify=notify)
    main_window.toolsWindow = None

    def open_item(item_id):
        if main_window.toolsWindow is None:
            main_window.toolsWindow = tw.ToolsWindow(main_window, host)
            main_window.toolsWindow.resize(1400, 900)
        w = main_window.toolsWindow
        w.show_item(item_id)
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    main_window.studiesWindow = None

    def open_studies():
        """The Studies window. In the reader, the clone chosen in it is kept through the reader's own preferences
        (setPreference), so that the reader's next save keeps it too; on another main window, in the
        preferences file."""
        from . import studyview
        if main_window.studiesWindow is None:
            reader = hasattr(main_window, 'setPreference') and hasattr(main_window, 'prefs')
            host = studyview.Host(
                chosen=(lambda: main_window.prefs.get('private_studies_dir')) if reader else None,
                choose=choose or ((lambda path: main_window.setPreference('private_studies_dir', path)) if reader
                                  else None),
                notify=notify)
            main_window.studiesWindow = studyview.StudiesWindow(main_window, host)
            main_window.studiesWindow.resize(1400, 900)
        w = main_window.studiesWindow
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    menu.toolActions = fill(menu, open_item, open_studies)
    menu.openItem = open_item
    menu.openStudies = open_studies
    if before is None:
        before = next((m for m in bar.findChildren(QtWidgets.QMenu)
                       if m.title().replace('&', '') == 'Help' and m.parent() is bar), None)
    if before is not None:
        bar.insertMenu(before.menuAction(), menu)
    else:
        bar.addMenu(menu)
    return menu
