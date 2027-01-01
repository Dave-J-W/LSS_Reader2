"""The experiment-type layout, as data (owner, 2026-12-01: "Propose a plan for making the data reduction workflow
customized to each experiment type ... Each experiment can have its own dynamics and burn test subtab, a subtab to
view raw data, configure reduction and see the fits, and a subtab to compare reduced data sets ... assume you are
replacing all the existing main tabs and cannibalizing them ... two designs hierarchies ... I want to see and try
both").

One table. ``CELLS[(experiment, stage)]`` is a page: the groups of its left column (each control with the place it
lives today) and its figures. Design A puts the experiments on the main tabs and the stages on the sub-tabs; design
B (stages on the main tabs) was tried and dropped (the owner, 2026-12-23: design A only).

``ROUTES`` sends each series kind that ``lss_core.series`` infers to its experiment and stage; that is how the
scan identification steers a scan to its pipeline (the window's "Data" dock). ``FROM_TABS`` lists, for every main
tab of today's window, where its functions go: nothing of today's window is left without a home (a test checks it).

Docs: ``docs/gui/experiment_layout.md``. Prototype: ``expgui/window.py``; Reflectivity (``expgui/refl.py``),
Fluorescence (``expgui/fluo.py``) and Alignment & beam (``expgui/align.py``) are functional, the other experiments
mock figures and curves.
"""

# ---- the experiments (columns) and the stages (rows) -----------------------------------------------------------

EXPERIMENTS = [   # (id, name, chip colour, what it is)
    ('reflectivity', 'Reflectivity', '#2f6fdf', 'Specular reflectivity: ROI sums of Pilatus frames, patched into R(Qz)'),
    ('gid', 'GID', '#1b9e77', 'Grazing-incidence diffraction: pinhole maps, Qxy and Qz cuts, peak fits'),
    ('fluorescence', 'Fluorescence', '#d95f02', 'XFNTR and EXAFS: MCA spectra, line fits, intensity against Qz or E'),
    ('gixos', 'GIXOS & diffuse', '#7570b3', 'Grazing-incidence off-specular and diffuse scattering: cuts against '
                                            'β, β − α, Qz, Qxy around the specular beam'),
    ('gisaxs', 'GISAXS', '#e7298a', 'Small-angle grazing incidence: qy cuts at the Yoneda band, qz cuts, q maps'),
    ('alignment', 'Alignment & beam', '#666666', 'Motor scans, sample height checks, direct beam and beam size: '
                                                  'what every experiment needs first'),
]
STAGES = [   # (id, name, what it is for)
    ('raw', 'Raw data', 'Look at what was measured, before any reduction: frames, spectra, monitors'),
    ('reduce', 'Reduce & fit', 'Configure the reduction, see it made at once, and see its fits'),
    ('dynamics', 'Dynamics & burn', 'How it changes with time or dose: burn tests and dynamics series'),
    ('compare', 'Compare', 'The saved reduced data of this kind, listed from the workbook and overlaid: by series, time or sample position'),
]
# A stage only some experiments have: experiment -> [(id, name, what it is for, the shared stage it goes before)].
# Reflectivity's Patching (the owner, 2026-12-23, #882: "Proposed, patching first"): Reduce & fit's joins, split off.
# GID's Map & cuts (classic) (#884, the owner, 2026-12-23: "a tab in gid just for the old style gid map and line cuts";
# on mockups m884a-b, Map and Cuts sub-tabs, after Reduce & fit): the old GUI's own pages, borrowed (expgui/gidclassic).
CLASSIC_TIP = ('The old GUI\'s own map and cuts, which select this series there, kept after a switch; GID › Reduce & '
               'fit shows the same map from the layout\'s patch.')
EXTRA_STAGES = {
    'reflectivity': [('patching', 'Patching', 'Join the scans into one curve and check each join: the joins table, '
                                              'their factors against the foils, a join\'s close-up and its dialog',
                      'reduce')],
    'gid': [('classic', 'Map & cuts (classic)', CLASSIC_TIP, 'dynamics')],
}
EXP_IDS = [e[0] for e in EXPERIMENTS]
STAGE_IDS = [s[0] for s in STAGES]          # the stages every experiment has
EXP_NAME = {e[0]: e[1] for e in EXPERIMENTS}


def stages_of(exp):
    """The stages of experiment ``exp`` in tab order, (id, name, what it is for): the shared ones with its own
    (``EXTRA_STAGES``) each before the shared stage it names."""
    out = []
    for s in STAGES:
        out += [x[:3] for x in EXTRA_STAGES.get(exp, []) if x[3] == s[0]]
        out.append(s)
    return out


def _all_stages():
    out = []
    for e in EXP_IDS:
        for s in stages_of(e):
            if s[0] not in [x[0] for x in out]:
                k = next((i for i, x in enumerate(out) if x[0] == next(
                    (y[3] for y in EXTRA_STAGES.get(e, []) if y[0] == s[0]), None)), len(out))
                out.insert(k, s)
    return out


ALL_STAGES = _all_stages()                  # every stage in tab order (names and tips for every experiment)
STAGE_NAME = {s[0]: s[1] for s in ALL_STAGES}
STAGE_TIP = {s[0]: s[2] for s in ALL_STAGES}


EXP_COLOUR = {e[0]: e[2] for e in EXPERIMENTS}

# ---- scan identification -> pipeline ---------------------------------------------------------------------------

# series kind (lss_core.series.KINDS, or the frame kind of lss_core.display for a burn) -> (experiment, stage)
ROUTES = {
    'reflectivity': ('reflectivity', 'reduce'),
    'burn-ref': ('reflectivity', 'dynamics'),
    'gid': ('gid', 'reduce'),
    'burn-gid': ('gid', 'dynamics'),
    'xfntr': ('fluorescence', 'reduce'),
    'energy': ('fluorescence', 'reduce'),         # EXAFS energy scans
    'burn-fluo': ('fluorescence', 'dynamics'),
    'gisaxs': ('gisaxs', 'reduce'),
    'gixos': ('gixos', 'reduce'),                 # not inferred yet: see the plan, "Identification"
    'direct_beam': ('alignment', 'reduce'),
    'alignment': ('alignment', 'raw'),
    'other': ('alignment', 'raw'),
}
# the reduction started for a series as soon as its data are on disk (the plan's "Reduce on arrival")
AUTO_REDUCTION = {
    'reflectivity': 'Ref Patch (joint fit) -> R, R/RF; saved with its recipe',
    'burn-ref': 'burn trend of the ROI sum, models compared, verdict',
    'gid': 'pinhole map and the Qxy cut of the whole map, peaks found and fitted',
    'burn-gid': 'burn trend of the GID peak (area, centre, FWHM), verdict',
    'xfntr': 'Fit lines (the reader\'s fit, XeRay beside) -> I(Qz)',
    'energy': 'Fit lines over the energy scan -> I(E)',
    'burn-fluo': 'the line\'s intensity against time, verdict',
    'gisaxs': 'qy cut at the Yoneda band, qz cut along the specular rod',
    'gixos': 'diffuse cuts against β − α and Qz about the specular beam',
    'direct_beam': 'beam position and size, counts per Monc',
    'alignment': 'scan fit (peak, edge, plateau), the sample height check',
}


def route(kind):
    """(experiment, stage) for a series kind; unknown kinds go to Alignment & beam, Raw data."""
    return ROUTES.get(kind, ROUTES['other'])


# ---- the pages ---------------------------------------------------------------------------------------------------
# A page: 'groups': [(title, [(control, today's place)])]; 'figures': [(figure kind, caption)].

def _g(title, *items):
    return (title, list(items))


CELLS = {
    # ---------------- Reflectivity
    ('reflectivity', 'raw'): dict(
        groups=[_g('Input', ('Series and its frames, in one action', 'Scan list + Pilatus frame list'),
                   ('Background frames', 'Pilatus tab, left panel')),
                _g('Frames', ('Movie, Sampled, First n, Sum', 'Pilatus tab display mode (F69)'),
                   ('Colour map, scale, limits (kept while playing)', 'Pilatus tab (F88)'),
                   ('Bad pixels, Ignore −ve', 'Pilatus and Reflectivity tabs')),
                _g('ROI', ('ROI close-up with its cues', 'Pilatus/Reflectivity ROI panel (F71, F97)'),
                   ('Saturation cue', 'Pilatus frame (F97)'))],
        figures=[('frame', 'Frame movie, log scale, ROI and both background boxes'),
                 ('roi_profile', 'ROI close-up: the profile across the boxes'),
                 ('roi_counts', 'ROI and background counts per point against Qz'),
                 ('monitor', 'Monc and absorber per point')]),
    ('reflectivity', 'reduce'): dict(
        groups=[_g('Input', ('Series (whole, all frames)', 'Scan list (series)')),
                _g('ROI', ('Size, background offset and direction, centre', 'Reflectivity tab ROI fields')),
                _g('Patch', ('Method: joint fit or legacy', 'Reflectivity tab / Preferences (D60)'),
                   ('Known foil ratio, threshold', 'Preferences > Ref Patch'),
                   ('Identical scans: summed, dropped or patched', 'Ref Patch window (F81)'),
                   ('Joins inline, doubtful ones opened', 'Ref Patch join windows (one each today)')),
                _g('Result', ('R or R/RF, Qc and electron density, Qoff (Propose)', 'Reflectivity tab (F79)'),
                   ('Normalisation factor, Qz²', 'Reflectivity tab'),
                   ('Error model, / gain, / photon', 'Errors pane, Reduction options')),
                _g('Save', ('Save… (a version with a note); saved automatically', 'Save beside Export (D56, D61)'),
                   ('File > Export… (.ort, _ref.txt, + covariance)', 'Export buttons, File > Export all (#287)'))],
        figures=[('refl', 'R against Qz, the patched curve; joins marked, provenance below'),
                 ('rrf', 'R/RF against Qz'),
                 ('joins', 'Join factors ± error against the known foil ratio'),
                 ('pulls', 'Residuals of the joint fit at each join (F74)')]),
    ('reflectivity', 'patching'): dict(
        groups=[_g('Input', ('Series (whole, all frames)', 'Scan list (series)')),
                _g('Patch', ('Method: joint fit or legacy', 'Reflectivity tab / Preferences (D60)'),
                   ('Between-scan step error', 'Preferences > Ref Patch (#520)'),
                   ('Joins: factor, step against the foils, flags', 'Ref Patch join windows (one each today)'),
                   ('A join: drop points, fitted or foils factor', 'Ref Patch join window (#881)'))],
        figures=[('refl', 'R against Qz, the patched curve, its joins shaded'),
                 ('joins', 'Join factors ± error against the known foil ratio')]),
    ('reflectivity', 'dynamics'): dict(
        groups=[_g('Input', ('Burn scans, several at once', 'Burn test window (Q-BURN-2)'),
                   ('Reflectivity at one Qz over a run', 'new (the Dynamics tab is GID and MCA today)')),
                _g('Model', ('Models compared, estimator', 'Burn test window'),
                   ('Time axis: clock or dose', 'Burn test window (F76)'),
                   ('The change that matters (%)', 'Burn test window')),
                _g('Verdict', ('"No change over 400 s?", time to a 5 % change', 'Burn test verdict card')),
                _g('Environment', ('Barrier, tensiometer, oxygen', 'F75 (to come)'))],
        figures=[('burn_trend', 'ROI sum against time, the models\' fits and their band'),
                 ('fixedq_time', 'R at a few Qz against time (repeats over the run)'),
                 ('verdict', 'Verdict')]),
    ('reflectivity', 'compare'): dict(
        groups=[_g('Sources', ('Every saved R of the workbook, newest first', 'Compare tab (F80)'),
                   ('Order: series, time, sx; Follow new', 'Compare tab'),
                   ('Files from disk', 'Plot tab')),
                _g('Display', ('Ratio to the first ticked', 'Compare tab'), ('R or R/RF, offset', 'Compare tab'))],
        figures=[('overlay_refl', 'Saved R curves overlaid (auto-populated as reductions are saved)'),
                 ('ratio', 'Each over the first ticked')]),
    # ---------------- GID
    ('gid', 'raw'): dict(
        groups=[_g('Input', ('GID levels and series, background frames', 'Pilatus tab, GID combo')),
                _g('Frames', ('Movie fixed in 2θ', 'Pilatus tab (M7); Experiment layout, GID › Raw data'),
                   ('Colour, scale, limits', 'Pilatus tab')),
                _g('Geometry', ('Pinhole, distance, S2D', 'GID worksheet window'))],
        figures=[('frame_gid', 'GID frame movie, fixed in 2θ'),
                 ('pinhole', 'Pinhole geometry: the column groups on the detector'),
                 ('monitor', 'Monc and absorber per frame')]),
    ('gid', 'reduce'): dict(
        groups=[_g('Map', ('Response, joins, background patch',
                           'GID worksheet, GID tab (#302); Experiment layout, GID › Reduce & fit (Response, Distance)'),
                   ('Colour and scale of the map', 'GID tab; Experiment layout, GID › Reduce & fit (Log scale)')),
                _g('Cuts', ('Qxy and Qz cuts, ranges "a – b"',
                            'Line/Area Cuts tab; Experiment layout, GID › Reduce & fit'),
                   ('Fit peaks, Fit options',
                    'Line/Area Cuts tab; Experiment layout, GID › Reduce & fit (fits with the window\'s options)')),
                _g('Tools', ('Form factor, patch relax',
                             'GID worksheet; Experiment layout, GID › Reduce & fit (Relax)')),
                _g('Save', ('Save… / File > Export…', 'Export GID, Save; Experiment layout, GID › Reduce & fit'))],
        figures=[('gid_map', 'The Qxy × Qz map'),
                 ('gid_cut', 'Qxy cut with its peak fits'),
                 ('gid_rod', 'Qz cut along a Bragg rod'),
                 ('gid_params', 'd-spacing and coherence length of each peak')]),
    ('gid', 'classic'): dict(
        groups=[_g('Input', ('The GID series on show, its scans and all their frames', 'Scan list, Select All')),
                _g('Map', ('GID Patch, Worksheet…, Form Factor, the cut direction and range',
                           'Pilatus tab; Experiment layout, GID › Map & cuts (classic), moved in whole')),
                _g('Cuts', ('Line/Area cuts of the map, Fit peaks',
                            'Line/Area Cuts tab; Experiment layout, GID › Map & cuts (classic), moved in whole')),
                _g('Save', ('Save result', 'GID menu Save to workbook, the cuts\' Save'))],
        figures=[('gid_map', 'The classic GID map'),
                 ('gid_cut', 'Line/Area cuts')]),
    ('gid', 'dynamics'): dict(
        groups=[_g('Input', ('Burn scans; interleaved GID and MCA runs',
                             'Burn test window, Dynamics tab (F115); Experiment layout, GID › Dynamics (Series)')),
                _g('Cuts', ('5 cuts spread over the run, All cuts, a selection',
                            'Dynamics tab; Experiment layout, GID › Dynamics')),
                _g('Model', ('Time axis: clock or dose; models; threshold',
                             'Burn test, Dynamics tab; Experiment layout, GID › Dynamics '
                             '(the burn test\'s defaults)'))],
        figures=[('cut_time_map', 'The line cuts as a Qxy × time map'),
                 ('peak_vs_time', 'Each peak\'s area, centre (d) and FWHM (coherence) against time'),
                 ('burn_trend', 'Burn: the peak area against time, the models\' fits')]),
    ('gid', 'compare'): dict(
        groups=[_g('Sources', ('Every saved GID cut and rod', 'Workbook (Timeline results)')),
                _g('Display', ('Linear ratio to the first ticked; Qxy cuts and Qz rods apart',
                               'Experiment layout, GID › Compare'))],
        figures=[('overlay_cuts', 'Saved cuts and rods overlaid, with their ratio'),
                 ('peak_positions', 'Peak positions of the saved cuts, by sample position')]),
    # ---------------- Fluorescence
    ('fluorescence', 'raw'): dict(
        groups=[_g('Input', ('The spectra; detector elements (7-element)', 'MCA tab, Preferences (D49)')),
                _g('Display', ('Log x/y, offset, legend, line markers', 'MCA tab (#170)'),
                   ('Calibration (eV for every file)', 'MCA tab Data strip, calibration (#353)'))],
        figures=[('mca_spectra', 'Spectra in eV, log y, line markers'),
                 ('monitor', 'Monc and live time per spectrum')]),
    ('fluorescence', 'reduce'): dict(
        groups=[_g('Input', ('Range (eV), one for all files', 'MCA tab Range (#349)')),
                _g('Fit', ('Fit lines; Fit options (shape, background, lines)', 'MCA tab (F110)'),
                   ('Sum All (window), Merge (XFNTR rule)', 'MCA tab (F65)'),
                   ('Legacy… (Fit, Fit All, Accept)', 'MCA tab (F86)')),
                _g('Check', ('The Fit check: windows, one fit with pulls, Kβ/Kα', 'MCA tab sub-tab (#354)')),
                _g('Save', ('Save… / File > Export… (_flu.txt)', 'MCA Export, Save'))],
        figures=[('mca_fit', 'One fit with its pulls, stepped through every fit as they come in'),
                 ('xfntr', 'The result: I against Qz with XeRay and the side-band sum; Qc dotted'),
                 ('kbka', 'Kβ/Kα per spectrum against the table')]),
    ('fluorescence', 'dynamics'): dict(
        groups=[_g('Input', ('Burn on the fluorescence line; MCA steps of a dynamics run', 'Burn test, Dynamics tab')),
                _g('Model', ('Time axis, models, threshold', 'Burn test window'))],
        figures=[('line_vs_time', 'The line\'s intensity against time or dose'),
                 ('burn_trend', 'Burn: models\' fits and verdict')]),
    ('fluorescence', 'compare'): dict(
        groups=[_g('Sources', ('Every saved fluorescence result', 'Workbook (Timeline results)')),
                _g('Display', ('Normalise at Qc, by series or time', 'new'))],
        figures=[('overlay_xfntr', 'Saved XFNTR curves overlaid'),
                 ('ratio', 'Each over the first ticked')]),
    # ---------------- GIXOS & diffuse
    ('gixos', 'raw'): dict(
        groups=[_g('Input', ('Off-specular frames; dark and background frames', 'Pilatus tab')),
                _g('Frames', ('The specular rod and the cut band drawn', 'Pilatus tab, Line/Area Cuts (F68)'))],
        figures=[('frame_gixos', 'Frame with the specular rod, the Yoneda wings and the cut band'),
                 ('monitor', 'Monc and absorber per frame')]),
    ('gixos', 'reduce'): dict(
        groups=[_g('Cuts', ('Direction, range, axes: β, β − α, α_f, Qz, Qxy', 'Line/Area Cuts (F59, F97)'),
                   ('Background subtraction, beam-stop mask', 'F104 (to come)')),
                _g('Views', ('GIOXS view and Export', 'Pilatus tab GIOXS')),
                _g('Save', ('Save… / File > Export… (for XModFit)', 'Export (B9)'))],
        figures=[('diffuse_cut', 'I against β − α at each Qz'),
                 ('diffuse_qz', 'Diffuse intensity against Qz at a fixed offset')]),
    ('gixos', 'dynamics'): dict(
        groups=[_g('Input', ('Repeats over time', 'new')), _g('Model', ('Time axis, threshold', 'Burn test'))],
        figures=[('line_vs_time', 'Diffuse intensity in the band against time')]),
    ('gixos', 'compare'): dict(
        groups=[_g('Sources', ('Saved diffuse cuts', 'Workbook'))],
        figures=[('overlay_cuts', 'Saved cuts overlaid')]),
    # ---------------- GISAXS
    ('gisaxs', 'raw'): dict(
        groups=[_g('Input', ('GISAXS frames, background', 'Pilatus tab')),
                _g('Frames', ('What they are divided by', 'the norm badge and the absorbers badge'),
                   ('Beam-stop mask drawn', 'F104 (to come)'))],
        figures=[('frame_gisaxs', 'Frame: the Yoneda band, the specular rod, the beam stop'),
                 ('monitor', 'Monc per frame')]),
    ('gisaxs', 'reduce'): dict(
        groups=[_g('Cuts', ('qy at the Yoneda band, qz along the rod', 'Pilatus tab GISAXS, Line/Area Cuts'),
                   ('q map with refraction (DWBA)', 'F104 (to come; BornAgain, #279)')),
                _g('Save', ('Save… / File > Export… (Export GISAXS)', 'Pilatus tab'))],
        figures=[('qy_cut', 'qy cut at the Yoneda band'), ('qz_cut', 'qz cut along the specular rod'),
                 ('frame_gisaxs', 'The q map')]),
    ('gisaxs', 'dynamics'): dict(
        groups=[_g('Input', ('Repeats over time', 'new'))],
        figures=[('line_vs_time', 'Yoneda peak intensity and position against time')]),
    ('gisaxs', 'compare'): dict(
        groups=[_g('Sources', ('Saved qy and qz cuts', 'Workbook'))],
        figures=[('overlay_cuts', 'Saved qy cuts overlaid')]),
    # ---------------- Alignment & beam
    ('alignment', 'raw'): dict(
        groups=[_g('Input', ('Any scan; several overlaid', 'SpecPlot tab')),
                _g('Display', ('X, Y, Y2, log, grid, legend, labels', 'SpecPlot tab'),
                   ('Normaliser, / gain, / photon', 'SpecPlot tab'))],
        figures=[('scan_plot', 'The scan as measured, overlaid')]),
    ('alignment', 'reduce'): dict(
        groups=[_g('Fit', ('Peak, edge, plateau', 'SpecPlot fit'),
                   ('Sample height check: FWHM against 65 µm, flatness', 'SpecPlot (F78)'),
                   ('Half-cut beam size', 'SpecPlot (F43)')),
                _g('Tools', ('g_l2, g_l3, absorber ratio', 'Calculations menu'))],
        figures=[('sh_check', 'Sample height scan: fit, FWHM against 65 µm, earlier sh scans'),
                 ('beam_size', 'Half-cut: the beam size from the edge')]),
    ('alignment', 'dynamics'): dict(
        groups=[_g('Input', ('sh scans and Monc over the session', 'Timeline tab (F83)'))],
        figures=[('sh_drift', 'Sample height over the session; resets marked'),
                 ('line_vs_time', 'Monc per second over the session')]),
    ('alignment', 'compare'): dict(
        groups=[_g('Sources', ('Saved scan fits', 'Workbook'))],
        figures=[('overlay_scans', 'sh scans of this sample overlaid')]),
}

# the session's own tab, outside the experiments (both hierarchies)
SESSION = dict(
    groups=[_g('Session', ('Timeline: scans, results, notes, resets', 'Timeline tab (F83)'),
               ('Every saved result, by experiment', 'Workbook, Compare tab'),
               ('File > Export…', 'this window\'s File menu (#795)')),
            _g('Files', ('Text files from disk: 1-D plots, 2-D maps', 'Plot and 2D_Plot tabs')),
            _g('Reduce on arrival', ('Reduce new data automatically', 'Live updates (#145), extended'),
               ('Remake stale results', 'Live remakes'))],
    figures=[('timeline', 'The session: one lane per experiment, results as they were made')])

# today's main tabs -> where their functions go: (experiment or 'session', stage or '')
FROM_TABS = {
    'SpecPlot': [('alignment', 'raw'), ('alignment', 'reduce')],
    'Pilatus': [('reflectivity', 'raw'), ('gid', 'raw'), ('gixos', 'raw'), ('gisaxs', 'raw'), ('gisaxs', 'reduce'),
                ('gid', 'classic')],
    'Reflectivity': [('reflectivity', 'reduce'), ('reflectivity', 'raw')],
    'Line/Area Cuts': [('gid', 'reduce'), ('gixos', 'reduce'), ('gisaxs', 'reduce'), ('gid', 'classic')],
    'MCA': [('fluorescence', 'raw'), ('fluorescence', 'reduce')],
    'Plot': [('session', ''), ('reflectivity', 'compare')],
    '2D_Plot': [('session', '')],
    'GID': [('gid', 'reduce')],
    'Burn test': [('reflectivity', 'dynamics'), ('gid', 'dynamics'), ('fluorescence', 'dynamics')],
    'Compare': [('reflectivity', 'compare')],
    'Dynamics': [('gid', 'dynamics'), ('fluorescence', 'dynamics')],
    'Timeline': [('session', ''), ('alignment', 'dynamics')],
}
