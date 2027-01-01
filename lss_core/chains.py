"""The pre-reduction chains as data (#938, stage 6 of the pre-reduction refactor #929): each kind of data's steps,
listed once, each with the function that does it, the settings it reads and what it gives; and each experiment's
own main steps after them. The owner, 2026-12-27: "One upside besides maintainability (in theory) is that generating
flow charts and other documentation is simpler."

- ``CHAINS``: {kind: (Step, ...)}, the pre-reduction of 'pilatus' (Pilatus frames), 'vortex' (Vortex spectra) and
  'columns' (SPEC columns), in the order the data go through it, as the code stands after stage 1 (#933);
- ``EXPERIMENTS``: {experiment: Reduction}, the step of its chain each experiment takes its data from and its own main
  steps (``docs/notes/2026-12-27-pre-reduction-walkthrough.md``, section 4);
- ``fields()``: every ``PreReduction`` setting a step reads; ``mermaid(kind)``: one chain as a Mermaid flow chart, the
  experiments hanging off the step they take; ``markdown()``: the page ``docs/chains.md``.

A step's ``function`` is 'module:qualname' ('lss_core.normalise:normalise_frame',
'lss_core.experiment:Experiment._frame_normalised'): named here, never imported, so that this module stays light and
free of Qt. Its ``reads`` are field names of ``lss_core.prereduce.PreReduction``. ``tests/test_chains.py`` keeps the
lists and the code together: every function named exists, a reduction calls every function of its chain, every name
read is a field, and every field is read by some step, so that no setting is added without saying where it acts.

``python -m lss_core.chains`` prints the page. It is committed as ``docs/chains.md`` and brought up to date before a
release, never per commit (AGENTS.md rule 11; the Tools item 'chains').
"""
import dataclasses
import re
import sys
from dataclasses import dataclass

from . import prereduce


@dataclass(frozen=True)
class Step:
    """One step: ``name`` (unique in its list), ``function`` ('module:qualname', what does it), ``reads`` (the
    ``PreReduction`` fields it depends on, () where none), ``gives`` (what it produces, a short phrase) and ``note``
    (what else a reader needs: where it is called from, what it leaves out)."""
    name: str
    function: str
    reads: tuple
    gives: str
    note: str = ''


@dataclass(frozen=True)
class Reduction:
    """An experiment's own reduction: ``chains``, the kinds of data it starts from; ``after``, the name of the step of
    its chain it takes the data from ('' for the chain's end, every chain's when it starts from several); ``steps``,
    its own main steps; ``note``."""
    chains: tuple
    after: str
    steps: tuple
    note: str = ''


TITLES = {'pilatus': 'Pilatus frames', 'vortex': 'Vortex spectra', 'columns': 'SPEC columns'}

ABOUT = {
    'pilatus': "The 100K and the 1M. Each frame is read, its pixels checked and given errors, and given one "
               "normalisation number, its divisor over its gain and its absorbers' factor; the line cuts, GIXOS and "
               "GISAXS divide the counts they use by it once (#935; `Experiment._cut_counts`, "
               "`Experiment._normalised_counts`), and the legacy error model and the Background frames normalise "
               "every pixel (`Experiment._frame_normalised`). Reflectivity and GID leave earlier and do the rest "
               "their own way.",
    'vortex': "One element or seven. Fluorescence's path: each spectrum read, normalised channel by channel and "
              "summed over the window (`Experiment._normalised`). EXAFS leaves after the read and does the rest point "
              "by point in its own loop (`lss_core.exafs`), the template for the other Vortex work (the "
              "walkthrough's section 2).",
    'columns': "The monitors, counters and clocks of a SPEC scan, as Alignment's curves take them "
               "(`Experiment.curve`). A monitor is a divisor and a witness, never corrected for the absorbers; a "
               "counter is divided, given its gain and its absorbers taken out; Seconds is a divisor and a time "
               "axis, Epoch a time axis only.",
}

CHAINS = {
    'pilatus': (
        Step('Upstream in camserver', 'lss_core.pilatus3:read_header', (),
             "the stored frame: camserver corrected each pixel's rate, then applied its flat field (quantised to "
             "1/1024), clamped full counters at Count_cutoff − 1 and set its masked pixels to −2, before writing the "
             "file; the header names its tables",
             "Nothing in the reader. pilatus3.read_header reads the header (exposure, Count_cutoff, threshold, "
             "flat-field file) that the exact flat field, the pixel errors and the tiers use."),
        Step('Read the frame', 'lss_core.images:read_pilatus', ('flat_field',),
             "the frame's counts, cached: for a PILATUS3 frame whose flat field is on file, camserver's flat field "
             "applied exactly, FF × round(stored / q) ('exact', the default, #390), or the values as stored "
             "('stored'); every other frame as stored",
             "TwoDDetector.openFile reads it with the detector's exact_flat_field, which experiment._pilatus sets "
             "from the setting; None follows images.FLAT_FIELD_EXACT, the old GUI's preference."),
        Step('Bad-pixel pass', 'TwoDDetector:TwoDDetector.removeBadPix', ('bad_pixel_iterations', 'bad_pixel_factor'),
             "hot pixels replaced by the mean of their four neighbours: those above (2 + 2i)/i × factor × that mean "
             "and above (√(frame mean) + 2)², i the iterations; none at 0 iterations, the default",
             "TwoDDetector.openFile calls it, on every Pilatus path that reads a frame (the cut, GIXOS, GISAXS, "
             "Reflectivity, GID and its Raw view, the Background frames), and Experiment.mean_frame on the frames a "
             "burn or Dynamics finds its rows in (#935). Reflectivity's own pass in its boxes (roi_bad_pixel_factor) "
             "is apart."),
        Step('Pixel errors', 'TwoDDetector:TwoDDetector._camserverErrors', ('flat_field',),
             "each pixel's σ from camserver's arithmetic (pilatus3.pixel_uncertainty, conservative: g√n on the "
             "counts the counter saw, times the flat field, plus the roundings), √value where it cannot be used "
             "(saturated, −2 and bad-pixel-replaced pixels); the saturated pixels flagged as lower bounds (#388)",
             "Only with the exact flat field: the stored one keeps √value everywhere. Cached per file "
             "(pilatus3.frame_errors). A detector without a record still has its full counters found (#462)."),
        Step('Pixel quality', 'TwoDDetector:TwoDDetector._camserverTiers', ('flat_field',),
             "each pixel's tier (pilatus3.mask_tiers, #391): camserver's −2 and the module edge never summed, the "
             "edge ramp kept out of background boxes, a chip boundary warned of",
             "None with the stored flat field. The 1M gets tier 0 at its negative pixels (#463). Reflectivity's "
             "boxes use the tiers (TwoDDetector.sumROI)."),
        Step('Divisor', 'lss_core.experiment:Experiment.frames', ('by',),
             "each frame's record with its divisor as its monitor: the point's Monc, Monp, counting time (Seconds) "
             "or 1 ('none')",
             "divisor.scan_values reads Monp, Seconds or ones. 'photons' divides by Monc; its photons are in the "
             "gain."),
        Step('Monitor error model', 'lss_core.divisor:error_model', ('by',),
             "the error model as the divisor needs it: the monitor's own term for Monc and Monp (0.04 % in the "
             "budget model, the default), none for the counting time and nothing; the legacy model refuses those two"),
        Step('Gain', 'lss_core.experiment:Experiment._scan_gain', ('by', 'gain', 'gain_monp', 'photons_dark'),
             "the scan's gain factor: S_ref/S of Monc (#M Monc Gain) or of Monp (where its header records it), or "
             "Monc's counts per incident photon at the scan's energy ('photons': the gain included, the dark rate "
             "subtracted at the scan's median rate); 1 for the counting time and nothing, and where the gain is not "
             "known",
             "experiment.monitor_factor for Monc, divisor.gain for the others (lss_core.monitor.gain_factor, "
             "lss_core.flux.photon_factor)."),
        Step('Absorber factor', 'lss_core.absorbers:model_for',
             ('absorbers', 'absfac', 'calibrated_foils'),
             "the factor per setting, A(n) = 1/T(n): the one given (absfac), 1.0 with the absorbers kept in, else "
             "the scan's own model at its energy (#W): the calibrated foils at every Al energy where they are "
             "preferred, else 50 µm Al per unit",
             "The one lookup every reduction and the dose take (#934), through Experiment._frame_absfac and "
             "absorber_model; prereduce.frame_factors gathers it with the gain and the divisor. A ValueError for "
             "absorbers in at an energy whose factor is not known."),
        Step('Normalise the frame', 'lss_core.normalise:divide_counts', (),
             "the frame's normalisation number n = M / (A(n) × gain) (normalise.counts_per_unit), and the counts a "
             "reduction uses divided by it once: a cut's sums, the band GIXOS sums, a whole frame, or Σ N / Σ n for "
             "frames summed (cuts.CountSum); σ = σ_I / n, the counting part, in the budget model (#935)",
             "Through Experiment._cut_counts (the cut, and so the diffuse track and the burns' GID cuts) and "
             "Experiment._normalised_counts (GIXOS, GISAXS). The legacy error model keeps R = I × A(n) × gain / M "
             "per pixel with the monitor's Poisson term I²/M³ (normalise.normalise_frame, "
             "Experiment._frame_normalised), as do the legacy mean, a background clipped by ignore negative and the "
             "Background frames' image (Experiment._background_image, TwoDDetector.sumFiles)."),
        Step('Monitor term', 'lss_core.normalise:frame_terms', (),
             "the frame's MonitorTerms (budget model): every sum over the frame carries Σ N × u_M / n, u_M the "
             "divisor's relative error, added to whole sums rather than pixel by pixel",
             "The cut (and so the diffuse track and the burns' GID cuts) and GIXOS carry them: on the raw counts at "
             "u_M / n (u_M / Σn for frames summed), the same amplitudes as on the normalised frame at u_M."),
    ),
    'vortex': (
        Step('Read the spectra', 'lss_core.experiment:Experiment.spectra', (),
             "one spectrum per point (mcafiles.read_mca, parsed once per file version), the elements in channels "
             "summed on the first one's axis (fitcore.fluorescence.combine_channels; a calibration that differs is "
             "flagged), with the block's Monc, real and live times, Qz and energy",
             "Upstream, the Xspress3 multiplies its counts by its own dead-time factor before writing (#@DCT, which "
             "lss_core.mcaelements reads); the Vortex records its real and live times (#@CTIME)."),
        Step('Divisor', 'lss_core.experiment:Experiment._normalised', ('by',),
             "what each spectrum is divided by: its block's Monc (the monitor given), the scan's Monp column (one "
             "spectrum to a point), its real time, or 1",
             "Fluorescence's divide_by None means the monitor as given (Monb, Mond or none), where every other "
             "reduction's None means Monc."),
        Step('Monitor error model', 'lss_core.divisor:error_model', ('by',),
             "as for the frames: the monitor's own term for Monc and Monp, none for the real time and nothing"),
        Step('Absorber factor', 'lss_core.absorbers:model_for',
             ('absorbers', 'absfac', 'calibrated_foils'),
             "A(n) at the scan's #A and energy (#W), as for the frames (fitcore.fluorescence.absorber_factor): one "
             "factor per scan",
             "The one lookup (#934), through Experiment._frame_absfac; EXAFS takes it at each point's energy."),
        Step('Gain', 'lss_core.experiment:monitor_factor', ('by', 'gain', 'gain_monp', 'photons_dark'),
             "S_ref/S of Monc, or per incident photon at the scan's energy with the dark rate subtracted at the "
             "spectrum's own Monc over real time (photons_dark, #936); Monp's S_ref/S where its header records it "
             "(divisor.gain)",
             "Scans whose gain is not known get no factor and are listed in the result's unknown_gain."),
        Step('Real/live', 'lss_core.fitcore.fluorescence:real_live', ('dead_time',),
             "each spectrum's dead-time factor, its real over its live time (#@CTIME)",
             "The one copy (#934) Fluorescence and EXAFS take. dead_time has one value, 'real/live'; the code does "
             "not consult the setting yet (the dead-time models of #612 would)."),
        Step('Normalise', 'lss_core.fitcore.fluorescence:normalise_spectrum', (),
             "per channel: counts / divisor × real/live × A(n) × gain; σ √N / M × real/live with the monitor's term "
             "(budget model), or Poisson on both (legacy)",
             "Without a divisor (monitor None) the spectrum stays raw counts."),
        Step('Window sum', 'lss_core.fitcore.fluorescence:window_sum', ('empty_window_one_count',),
             "Σ over the window (keV, clipped to the spectrum) and its error, the monitor's term taken off each "
             "channel and put on the sum (budget model); a window with no count gets one count's error "
             "(empty_window_one_count, #936, as EXAFS's)"),
        Step('Slow points out', 'lss_core.experiment:Experiment._slow_out', ('slow_points_out',),
             "the points whose Monc counted below 2000 counts/s of real time (a beam off or slow) left out and said "
             "(slow_points_out, #936, as EXAFS does)",
             "The monitor rule at level 1 or more leaves them out itself; EXAFS takes the option as its "
             "min_monitor_cps."),
    ),
    'columns': (
        Step('Read the SPEC file', 'spec_routines:specread', (),
             "every scan's columns (a column is kept only where every row has a value) and header: #A (the "
             "absorbers), #W (the energy), the #M gain lines",
             "Read once per file version by Experiment; Scan.columns and Scan.parameters hold it."),
        Step('Divisor', 'lss_core.experiment:Experiment.curve', ('by',),
             "a column over Monc (photons too), Monp, the counting time (Seconds) or nothing, never over itself; "
             "σ Poisson on both, √y / M over the counting time, which carries no error of its own",
             "PreReduction.curve_kw names the column for Alignment's curves; the timeline's height fits divide by "
             "divisor.scan_values."),
        Step('Gain', 'lss_core.experiment:monitor_factor', ('by', 'gain', 'gain_monp', 'photons_dark'),
             "S_ref/S of Monc, or per incident photon at the scan's energy with the dark rate subtracted at the "
             "scan's median rate; Monp's S_ref/S where its header records it (divisor.gain)"),
        Step('Columns the absorbers reach', 'lss_core.experiment:_monitor_like', (),
             "which columns are a detector's reading: the monitors (Mon…), Seconds, Epoch and time never pass the "
             "absorbers (Monc and Monp sit upstream of them)"),
        Step('Absorbers out', 'lss_core.experiment:Experiment.absorber_model', ('absorbers', 'calibrated_foils'),
             "a detector's column × A(n) at each point's setting (the scan's Absorber column, else its #A), from the "
             "scan's own model at its energy; where that is not known the column stays as recorded and its name "
             "says so",
             "absfac is not read here: Experiment.curve takes the scan's own model whatever factor is given."),
    ),
}

EXPERIMENTS = {
    'Reflectivity': Reduction(('pilatus',), 'Monitor error model', (
        Step('ROI boxes', 'lss_core.reflectivity:frame_row', (),
             "one point per frame: the signal box less the background boxes, over the frame's divisor (the spot "
             "found frame by frame on the 1M; the tiers kept out as their roles say; a box holding a full counter "
             "flagged, and left out of the patch by default, saturated='exclude')"),
        Step('Absorbers out', 'lss_core.experiment:Experiment._absorber_factors', ('absorbers', 'calibrated_foils'),
             "each scan's rows × A(n) from its #A at its energy (Experiment.absorber_model), the foils' prior moved "
             "into those units; a factor not known: kept in, and said. R and R/R_F are the same either way (I57)",
             "absfac is not read here: a factor given does not reach Reflectivity."),
        Step('Patch', 'lss_core.reflectivity:patch', (),
             "the scans joined: the joint fit (the default) with the foils' prior and the between-scan steps, or the "
             "legacy patch; repeats merged first (reflectivity.merge_identical)"),
        Step('R and R/R_F', 'lss_core.reflectivity:finish', (),
             "R normalised to 1 below Qc (and by a typed norm_factor), Qoff, R/R_F"),
    ), "The gain and per photon do not apply: the patch takes each scan's level out."),
    'GID': Reduction(('pilatus',), 'Gain', (
        Step('Frame scale', 'lss_core.gid:frame_scale', ('by', 'absorbers', 'absfac', 'calibrated_foils',
                                                         'photons_dark'),
             "what each frame over its divisor is multiplied by: its gain ('monitor'), × A(n) ('absorbers'), or "
             "× A(n) × Monc's counts per incident photon ('photons', the dark rate subtracted at the scan's Monc "
             "rate, GIDFrame.rate, photons_dark, #936)",
             "Its absorber factor is the one lookup (absorbers.model_for, #934), the calibrated foils as the "
             "preference says (GIDParams.calibrated_foils). PreReduction.gid_params turns the settings into "
             "GIDParams' normalise, gain, absfac and calibrated_foils."),
        Step('Background in counts', 'lss_core.pinhole:frame_counts', (),
             "N − kB on the pixels counted, variance N + k²σ_B²: B the Background frames' image made by the whole "
             "chain (Experiment._background_image), k = factor × M / (A(n) × gain) (normalise.counts_per_unit)",
             "The legacy patch does the same in gid.net_frame."),
        Step('Per-frame weights', 'lss_core.pinhole:frame_weights', (),
             "W = M / scale × the footprint fraction at the column's 2θ × the polarisation P(2θ, β), per pixel: the "
             "only place the normalisation enters the map"),
        Step('Pinhole map', 'lss_core.gid:pinhole_patch', (),
             "each Qz level mapped, each column at its own 2θ with the response mode, frames merged into bins as a "
             "ratio of sums (Σ counts / Σ W); the levels joined at the set's calibrated S4–detector distance"),
        Step('Cuts and rods', 'lss_core.experiment:GIDResult.cut', (),
             "a band of the map summed along Qxy or Qz, with the join part shared by a level (gid.cut_map)"),
        Step('Raw data view', 'lss_core.experiment:Experiment.gid_view_image',
             ('by', 'gain', 'gain_monp', 'photons_dark', 'absorbers', 'absfac', 'calibrated_foils'),
             "one frame over its divisor, times that divisor's gain or per incident photon "
             "(Experiment._scan_gain, #961), with the absorbers out (A(n)), on its pixels' 2θ and β"),
    ), "The gain is GIDParams.gain's (Experiment._scan_gain); the absorbers and per photon are the frame scale's."),
    'GIXOS and the diffuse track': Reduction(('pilatus',), '', (
        Step('Mean frame of each group', 'lss_core.gioxs:mean_frame', (),
             "the normalised frames in groups of aveframe (all in one by default), each group's mean (Σ / n, "
             "√Σσ² / n), over the band's columns only (#935: nothing else is summed)"),
        Step('Qz profile of the band', 'lss_core.gioxs:profile', (),
             "the mean frame summed over the band's columns (the direct beam's ± 4 by default) against Qz, every "
             "group at the first frame's geometry"),
        Step('Background and neighbours', 'lss_core.gioxs:subtract_and_average', (),
             "the Background frames' profile (their image from the whole chain, in the same columns at the "
             "sample's geometry) subtracted row by row, then avepoint neighbours averaged, the errors exact (#448)"),
        Step('Diffuse track', 'lss_core.experiment:Experiment.diffuse_track', (),
             "per frame, a cut over the band with the background subtracted and its points summed (gioxs.cut_total: "
             "a frame's monitor amplitudes linearly, then in quadrature), against the clock or the exposure; "
             "trends.compare of the frames"),
    ), "GIXOS reduces the frames as Experiment._gioxs_frames normalises them (gioxs.reduce); the track goes through "
       "Experiment.cut."),
    'GISAXS': Reduction(('pilatus',), 'Normalise the frame', (
        Step('Frames summed', 'lss_core.cuts:CountSum.result', (),
             "several frames as the window's Sum All: their raw counts and counting variances summed and divided "
             "once by Σ n, Σ N / Σ M (#935; cuts.sum_frames, the normalised frames weighted, in the legacy model)"),
        Step('q map', 'lss_core.gisaxs:qmap', (),
             "the frame regridded linearly onto a (Qxy, Qz) grid at the first frame's geometry, with the "
             "regridding's weights"),
        Step('Cuts', 'lss_core.gisaxs:cut', (),
             "every bin of a band summed, both ends included, the error exact through the regridding's weights"),
        Step('Track', 'lss_core.experiment:Experiment.gisaxs_track', (),
             "a band's intensity and position frame by frame against time"),
    ), "The raw-counts mode (a preference) takes the frames as read, before the divisor, their mean when several. "
       "The Background frames' image is taken from the frames' sum (CountSum.result), or from each normalised frame "
       "first where ignore negative clips it (normalise.subtract_background)."),
    'Line cuts': Reduction(('pilatus',), '', (
        Step('Background subtracted', 'lss_core.experiment:Experiment._background_cut', (),
             "factor × B taken off each frame, B the Background frames' image made by the whole chain: its cut off "
             "each frame's cut, or B off the frames' sum (CountSum.result); variance σ² + factor² σ_B², B's monitor "
             "terms added at −factor. With ignore negative, B off each normalised frame and its negative pixels set "
             "to 0 first (normalise.subtract_background)"),
        Step('Sum All', 'lss_core.cuts:CountSum.result', (),
             "the frames summed as a ratio of sums, Σ N / Σ n, their raw counts summed and divided once (the "
             "owner's F91, the default; #935), or the old GUI's mean of the normalised frames (cuts.mean_frame); "
             "with reject, the pixels Poisson cannot explain from the other frames left out first (stack.find)"),
        Step('Cut', 'lss_core.cuts:frame_cut', (),
             "a direction ('Q H', 'Q V', 'Pix H', 'Pix V') and a range, on pixels, angles, Q or a diffuse axis"),
        Step('Peak fits', 'lss_core.experiment:CutResult.fit', (),
             "the peaks of every cut (fitcore.peaks.fit_all), as the window's Fit peaks"),
    )),
    'Fluorescence (XFNTR)': Reduction(('vortex',), '', (
        Step('Monitor rule', 'lss_core.experiment:Experiment._fluorescence_doubt', (),
             "with the rule on (level 1 or more), the points where Monc, Monp and the elastic disagree left out "
             "(monitordoubt), and said"),
        Step('Fit lines', 'lss_core.experiment:FluorescenceResult.fit_lines', (),
             "the line fitted in each spectrum: escapes, pile-up, the live-channel guard"),
        Step('Per-element fits', 'lss_core.experiment:FluorescenceResult.fit_elements', (),
             "each element of a multi-element file fitted on its own"),
        Step('Repeats merged', 'lss_core.experiment:FluorescenceResult.merge', (),
             "rows within a window in Qz merged (fitcore.fluorescence.merge_rows), the Qz jitter added to the "
             "errors"),
    ), "Beam-off and slow points leave only with the monitor rule on, and an empty window gives 0 with error 0 (the "
       "walkthrough's section 2; decisions 1 and 2 of its section 6 would follow EXAFS)."),
    'EXAFS': Reduction(('vortex',), 'Read the spectra', (
        Step('Beam off or slow', 'lss_core.exafs:_too_slow', (),
             "a point whose monitor counted nothing, or below 2000 counts per second of real time "
             "(min_monitor_cps), left out and counted in the notes"),
        Step('Absorbers at the point', 'lss_core.exafs:_absorber', ('absorbers', 'absfac', 'calibrated_foils'),
             "A(n) at the point's own #Energy ('point', the default) or at the scan's #W ('scan'): the calibrated "
             "foils or 50 µm Al per unit, or the factor given"),
        Step('μ at the point', 'lss_core.exafs:exafs', ('by', 'gain', 'gain_monp', 'photons_dark', 'dead_time'),
             "IF = the window's raw counts (fitcore.fluorescence.window_sum on the spectrum's energy axis) × "
             "real/live × A(n); I0 = the block's Monc over its gain, or per incident photon at the point's own "
             "energy (exafs._photon_g, the dark rate subtracted at the point's own Monc over real time, "
             "photons_dark, #936), Monp from the scan's column, the real time, "
             "or 1; μ = IF / I0, its counting error from at least one count",
             "real/live is applied always here too; the setting is not consulted. exafs._pre_keywords turns a "
             "PreReduction into the loop's keywords; exafs.fitted fits each point's line instead (Fit lines)."),
        Step('Monitor rule', 'lss_core.exafs:ExafsResult.recut', (),
             "its own judge: the elastic witness, a step at a Monc drop, a drift on each side of the edge; levels "
             "0–3; cut again without reading again"),
        Step('Scans merged', 'lss_core.exafs:ExafsResult.merge', (),
             "the rows of every scan within a tolerance in energy added, Σ IF / Σ I0"),
        Step('Athena/Larch file', 'lss_core.exafs:ExafsResult.save', (),
             "a column file Athena and Larch read, with its provenance header"),
    ), "Its own per-point loop is the pre-reduction of EXAFS: it does not use the chain's later steps."),
    'Alignment': Reduction(('columns',), '', (
        Step('Scan-shape fits', 'lss_core.fitcore.peaks:fit_scan', (),
             "a peak, an edge or a box fitted to the curve; a sample-height scan with the height-scan options"),
        Step('Beam height', 'lss_core.experiment:Experiment.beam_height', (),
             "1.0645 × the median rising-edge FWHM of the sample-height scans (dose.height_scan_data: the Pilatus "
             "counter over Monc, or over the monitor the page gives; dose.rising_edge)"),
        Step('Beam width', 'lss_core.experiment:Experiment.beam_width', (),
             "from the S1 slit scans' profiles (dose.slit_profile), the counter as recorded: a monitor downstream "
             "of S1 would divide the profile out"),
        Step('g_l2 and g_l3', 'lss_core.alignment:fit_g_l2', (),
             "the height scans' centres against the incidence angle, offset − length × sin α, for g_l2 (and "
             "g_l2 − g_l3, alignment.fit_g_l3)"),
        Step('Absorber ratio', 'lss_core.alignment:fit_absorber_ratio', (),
             "an absorber scan's ratio, source rate and dead time, from its counts over Monc and Seconds"),
    )),
    'Dynamics and burns': Reduction(('pilatus', 'vortex'), '', (
        Step('Burn frames', 'lss_core.experiment:Experiment.burn', (),
             "a burn's frames: in reflectivity geometry Reflectivity's boxes (Experiment.reflectivity), in GID "
             "geometry each frame's line cut ('Pix H' over the mean frame's signal rows, burn.signal_rows)"),
        Step('Frame readings', 'lss_core.burn:measure_gid', (),
             "each frame's profile read by the template, the moments or a fit"),
        Step('One clock', 'lss_core.dynamics:run', (),
             "a run's GID frames' cuts and MCA spectra (Fluorescence's, Fit lines) on one time axis "
             "(dynamics.gid_times, dynamics.mca_times), its peaks followed (dynamics.follow_peaks)"),
        Step('Fluorescence burn', 'lss_core.experiment:Experiment.burn_fluorescence', (),
             "an MCA series' line, fitted in each spectrum on Dynamics' clock, made a burn (burn.from_line)"),
        Step('Trends', 'lss_core.burn:analyse', (),
             "each quantity's trend against time or dose, with its threshold and confidence"),
        Step('Dose', 'lss_core.dose:scan_dose', (),
             "photons (or Monc counts) through the absorbers per point, per mm² with the beam's size",
             "Its absorbers (dose.absorber_factor) take the calibrated foils whatever calibrated_foils says "
             "(decision 4 of the walkthrough's section 6)."),
    ), "A burn in reflectivity geometry takes the frames as Reflectivity does, after the monitor error model."),
    'The timeline': Reduction(('columns',), 'Divisor', (
        Step('Spans and steps', 'lss_core.timeline:build', (),
             "each scan's span on one clock, the motor steps and the dated comments"),
        Step('Height-scan fits', 'lss_core.fitcore.peaks:fit_super_gaussian', (),
             "each sample-height scan's Pilatus counter over the divisor (divisor.scan_values) fitted by a "
             "super-Gaussian"),
        Step('Dose by spot', 'lss_core.timeline:dose_track', (),
             "the dose of every scan with a position (Experiment.dose), by spot, and its fraction of the nearest "
             "burn test's dose"),
    )),
}


def steps():
    """(where, Step) for every step: each chain's, where its kind, then each experiment's, where its name."""
    for kind, chain in CHAINS.items():
        for s in chain:
            yield kind, s
    for name, red in EXPERIMENTS.items():
        for s in red.steps:
            yield name, s


def fields():
    """Every PreReduction field some step reads, in the object's field order (any other name read after them, sorted,
    so that a test sees it)."""
    read = {n for _where, s in steps() for n in s.reads}
    order = [f.name for f in dataclasses.fields(prereduce.PreReduction)]
    return tuple(n for n in order if n in read) + tuple(sorted(read - set(order)))


def readers(field):
    """[(where, step name)] of the steps that read ``field``."""
    return [(where, s.name) for where, s in steps() if field in s.reads]


def _title(where):
    return TITLES.get(where, where)


# ---- Mermaid

_ENTITIES = (('#', '#35;'), ('"', '#34;'), ('<', '#60;'), ('>', '#62;'))


def mermaid_text(text):
    """``text`` as it stands inside a quoted Mermaid label: '#', '"', '<' and '>' as entity codes ('#' first)."""
    for a, b in _ENTITIES:
        text = text.replace(a, b)
    return text


def _label(lines):
    return '<br/>'.join(mermaid_text(t) for t in lines if t)


def node_id(where, k=None):
    """The Mermaid id of step ``k`` of the chain ``where``, or (``k`` None) of the experiment ``where``."""
    if k is not None:
        return '%s%d' % (where, k)
    return 'exp_' + '_'.join(w for w in re.split(r'[^0-9a-z]+', where.lower()) if w)


def mermaid(kind):
    """The chain ``kind`` as a Mermaid ``flowchart TD``: one box per step (its name, its function and the settings it
    reads), an arrow to the next, and each experiment that starts from it hanging off the step it takes (its name and
    its own steps' names)."""
    chain = CHAINS[kind]
    out = ['flowchart TD']
    for k, s in enumerate(chain):
        out.append('    %s["%s"]' % (node_id(kind, k), _label(
            [s.name, s.function, ('reads: ' + ', '.join(s.reads)) if s.reads else ''])))
    for k in range(1, len(chain)):
        out.append('    %s --> %s' % (node_id(kind, k - 1), node_id(kind, k)))
    names = [s.name for s in chain]
    for name, red in EXPERIMENTS.items():
        if kind not in red.chains:
            continue
        at = names.index(red.after) if red.after else len(chain) - 1
        out.append('    %s(["%s"])' % (node_id(name), _label([name] + ['- ' + s.name for s in red.steps])))
        out.append('    %s --> %s' % (node_id(kind, at), node_id(name)))
    return '\n'.join(out) + '\n'


# ---- the page

def _cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def _table(chain):
    out = ['| # | Step | Function | Settings read | Gives |', '|---|---|---|---|---|']
    for k, s in enumerate(chain, start=1):
        out.append('| %d | %s | `%s` | %s | %s |' % (k, _cell(s.name), s.function,
                                                   ', '.join('`%s`' % n for n in s.reads) or '–', _cell(s.gives)))
    out.append('')
    noted = [s for s in chain if s.note]
    if noted:
        out += ['- **%s.** %s' % (s.name, s.note) for s in noted]
        out.append('')
    return out


def _starts(red):
    if red.after:
        return ('Takes **%s** after *%s*, and does the rest its own way.' % (_title(red.chains[0]), red.after))
    return 'Takes the end of %s.' % ' and '.join('**%s**' % _title(k) for k in red.chains)


INTRO = (
    "The reader has three kinds of data, and each goes through one pre-reduction before an experiment does its own "
    "work (the owner, 2026-12-27: \"there's really only three kinds of data: monitors, pilatus, vortex\"). Each step "
    "below names the function that does it (`module:qualname`), the settings of `PreReduction` "
    "(`lss_core/prereduce.py`, the object every reduction takes as `pre=`) that it reads, and what it gives. Each "
    "experiment takes its data from one step of a chain, most often the last, and does the rest its own way. A(n) is "
    "the absorbers' factor at setting n, 1/T(n); M the divisor; S_ref/S a monitor's gain correction.",
    "These are the chains of `lss_core`, which the Experiment layout's pages and scripts call; the old GUI's own "
    "paths are not listed. `tests/test_chains.py` checks the lists against the code: every function named exists, a "
    "reduction calls every function of its chain (a cut, Fluorescence and a curve, traced), every setting read is a "
    "field of `PreReduction`, and every field is read by some step.",
)


def markdown():
    """The page ``docs/chains.md``: a short introduction, each chain (its steps as a table, their notes, its Mermaid
    chart, the experiments that start from it), each experiment's own steps, and where each setting acts."""
    out = ['# The pre-reduction chains', '',
           'Made by `python -m lss_core.chains` from the lists in `lss_core/chains.py` (#938, stage 6 of the '
           'pre-reduction refactor #929). Brought up to date before a release (AGENTS.md rule 11), never by hand.', '']
    for para in INTRO:
        out += [para, '']
    for kind, chain in CHAINS.items():
        out += ['## %s (`%s`)' % (TITLES[kind], kind), '', ABOUT[kind], '']
        out += _table(chain)
        out += ['```mermaid', mermaid(kind).rstrip('\n'), '```', '']
        starters = [(n, r) for n, r in EXPERIMENTS.items() if kind in r.chains]
        if starters:
            out += ['Experiments that start here: %s.' % '; '.join(
                '%s (%s)' % (n, ('after *%s*' % r.after) if r.after else 'at its end') for n, r in starters), '']
    out += ['## The experiments', '',
            "Each experiment after the pre-reduction (the walkthrough's section 4, "
            '`docs/notes/2026-12-27-pre-reduction-walkthrough.md`): where it takes its data from, then its own main '
            'steps.', '']
    for name, red in EXPERIMENTS.items():
        out += ['### ' + name, '', _starts(red), '']
        out += _table(red.steps)
        if red.note:
            out += [red.note, '']
    out += ['## Where each setting acts', '',
            'Every field of `PreReduction`, its default and the steps that read it.', '',
            '| Setting | Default | Read by |', '|---|---|---|']
    for f in dataclasses.fields(prereduce.PreReduction):
        by = {}
        for where, name in readers(f.name):
            by.setdefault(_title(where), []).append(name)
        out.append('| `%s` | `%r` | %s |' % (f.name, f.default, _cell(
            '; '.join('%s: %s' % (w, ', '.join(ns)) for w, ns in by.items()) or 'no step')))
    out += ['', '## How this page is made', '',
            'The lists are `CHAINS` and `EXPERIMENTS` in `lss_core/chains.py`. `python -m lss_core.chains > '
            'docs/chains.md` writes this page; the Tools item "The pre-reduction chains" runs the same '
            '(`lss_toolbox/catalog.py`, id `chains`). A function renamed or moved, or a setting added, fails '
            '`tests/test_chains.py` until the lists say so. The page is refreshed before a release, and '
            '`pytest -m release` checks that it is current.']
    return '\n'.join(out).rstrip('\n') + '\n'


def main():
    """Print the page, UTF-8 with Unix line ends whatever the console's encoding."""
    text = markdown()
    buf = getattr(sys.stdout, 'buffer', None)
    if buf is None:
        sys.stdout.write(text)
    else:
        sys.stdout.flush()
        buf.write(text.encode('utf-8'))
        buf.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main())
