"""Fit lines' orchestration, without Qt (#399, the experiment layout's part 2). The main window's MCA tab and the
experiment layout's Fluorescence › Reduce & fit run Fit lines through this module, so that one series gives the same
rows, command and notices in both:

- ``plan`` makes the decisions before the fit: one energy axis, the #@CHANN and channel-width checks, the range
  typed, a centre outside it, the options, the beam energy (#459), the recommender's experiment type (#485);
- ``run`` fits in a process of its own (lss_core.procjob, stopped at once; a thread when worker processes are off);
  the window runs ``Plan.job()`` with ``Plan.engine_kwargs`` through its own runInBackground instead, for its live
  drawing. Both go through the one entry of the fit, ``fitcore.model`` (#739 step 9): its first half,
  ``fit_sum``, with the plan's decisions as its options (``Plan.engine_options``), and after it its second,
  ``fit_rest``, which fits the elements under 'two-models' and names the main result (``run_elements``,
  ``name_main``; the files' line naming it, ``main_line``, and Combined's rows, ``main_rows``);
- ``outcome`` turns the fit into the result rows, the recipe's settings, the command, the list's tooltip and the
  notices, ``recipe_line`` and ``fluorescence_recipe`` into a recipe lss_core.live remakes;
- the per-element fits after the sum (#570): their series, dead-time factors and options (``elements_series``,
  ``elements_dt_factors``, ``elements_options``; ``elements_inputs`` from the core's result), the fit
  (``run_elements``), its rows, command and workbook item (``elements_rows``, ``elements_command``,
  ``elements_item``, ``elements_key``) and one point of it as the Elements page shows it (``elements_point``);
- the Fit check's numbers (mcacheck, #354): ``check_strip``, ``check_base``, ``check_fits``, ``check_x`` and the
  partner line's fit (``partner_areas``).

The fits are lss_core.fitcore's, unchanged. Moved from mainwindow.py (MainWindow.mcaFitLines and its helpers): the
window keeps only what it reads from its widgets, draws and keeps."""
import copy
import dataclasses

import numpy as np

from . import mcapresets
from . import preferences as prefs_store
from . import procjob
from .fitcore import fluorescence, mca_checks, peaks
from .fitcore import target as fit_targets

# the Fit options' line width (#344): the choice -> fit_line_series' detector_width
WIDTHS = {'auto': None, 'detector': True, 'sum': False}
# the Fit options' Si escape (#366): the choice -> fit_line_series' strip_escapes
ESCAPES = {'none': False, 'strip': True, 'auto': 'auto', 'fit': 'fit'}
DEFAULT_OPTIONS = peaks.FitOptions(background='quadratic', n_peaks=1)     # the preference 'mca_fit''s default
WIDTH_SKIPPED = ('the channel-width check was not made: it needs raw counts (whole numbers), and these are '
                 'scaled (a live-time factor, for one). The fit is not affected.')
# The Fit options' energies (FitOptions' centres, x_range, fwhm, window): the fit works in keV, the MCA tab in eV
# since 2026-12-01, so the dialog shows and reads the tab's units and the options are kept, and saved, in keV
# with x_units 'keV' (the owner, 2026-12-08, "Fix it completely": a centre typed as 8070 eV had gone to the fit
# as 8070 keV, and the reader's fit found no line on any spectrum).
ENERGIES = ('centres', 'x_range', 'fwhm', 'window')
# Options saved without x_units hold what was typed: since 2026-12-01 the tab's eV. A value no line can have in
# keV is read as eV: a centre or range bound at or above 100 (the detectors read up to about 40 keV), a fixed
# FWHM at or above 2, a window half width at or above 5. Smaller values were typed in keV and stay.
EV_FROM = {'centres': 100.0, 'x_range': 100.0, 'fwhm': 2.0, 'window': 5.0}
# fit_lines' keywords among the recipe's settings (Outcome.lines_fit), for FluorescenceResult.fit_lines(**...)
FIT_LINES_KEYS = ('options', 'poisson', 'detector_width', 'noise_kev', 'strip_escapes', 'credible', 'error_scale',
                  'noise_set', 'beam_kev',    # and 'pileup' (#421), in lines_fit only when the correction is on,
                  #                             'escape_scale' (#548) only where the scan's own scale is not 1, and
                  #                             'target' (#738 A2, fitcore.target) only where Target is pinned
                  'family', 'fallback', 'limits_when_refused', 'width_from_run',   # the preset's (#738 A1b)
                  'family_lines', 'family_ratios')                                 # and the family's (#739 (c))
# those six at the values every recipe before #738 (the family's: before #739 (c)) was made with: a recipe names one
# only where it differs
PRESET_FIT_DEFAULTS = {'family': None, 'fallback': True, 'limits_when_refused': True, 'width_from_run': True,
                       'family_lines': 'none', 'family_ratios': 'table'}
# the recommender's fit (fluorescence.fit_line_series_recommended) chooses these itself
NOT_RECOMMENDED = ('family', 'fallback', 'limits_when_refused', 'width_from_run', 'family_lines', 'family_ratios')
DIFFERENT_AXES = 'The selected spectra have different energy axes; fit them in groups with the same axis.'
STOPPED = 'Fit lines: stopped; the fits and plots are as they were.'
STOPPED_AT = ('Fit lines: stopped at %d of %d; what was drawn stays, marked "not saved", and the results are as they '
              'were.')        # #743 (e): the live display after Stop (the window's; the Experiment layout says STOPPED)
FAILURES = (np.linalg.LinAlgError, ValueError, RuntimeError, FloatingPointError)


class Refused(ValueError):
    """A series Fit lines does not fit as one (``DIFFERENT_AXES``); the window says it in a message box."""


def escape_key(value):
    """'none', 'strip', 'auto' or 'fit' for a kept strip_escape (True, False or a name)."""
    return {True: 'strip', False: 'none'}.get(value, value) if value in (True, False, 'auto', 'fit', 'none',
                                                                         'strip') else 'strip'


def line_options(prefs):
    """The MCA "Fit lines" options F90 P2 and P3 (preference 'mca_line_options' of ``prefs``): width ('auto',
    'detector' or 'sum'; #344), detector_width (what fit_line_series takes for it: None, True or False), noise_kev,
    strip_escape. Options kept before #344 hold only detector_width: True reads as 'detector', False (the old box's
    default) as 'auto'."""
    lo = dict(prefs_store.DEFAULTS['mca_line_options'])
    kept = dict((prefs or {}).get('mca_line_options') or {})
    if 'width' not in kept:
        kept['width'] = 'detector' if kept.get('detector_width') else 'auto'
    lo.update(kept)
    if lo['width'] not in WIDTHS:
        lo['width'] = 'auto'
    lo['detector_width'] = WIDTHS[lo['width']]
    return lo


def poisson(prefs):
    """True when Fit lines fits each spectrum by Poisson maximum likelihood (F90 P1): the default since 2026-11-24
    (C47). The legacy switch 'mca_fit_data_weights' gives least squares weighted by the data's σ, as before."""
    return not bool((prefs or {}).get('mca_fit_data_weights', False))


def noise_set(line_opts):
    """True where the user has set the detector noise of the Fit lines options (fluorescence.noise_was_set: the
    options' 'noise_set', or, for options kept before that key existed, a noise other than the default)."""
    return fluorescence.noise_was_set(line_opts, prefs_store.DEFAULTS['mca_line_options']['noise_kev'])


def options_from_saved(saved, default):
    """FitOptions in keV from a saved 'mca_fit' dict (preferences or a workbook), and a note naming the energies
    read as eV ('' when none was)."""
    d = dict(saved or {})
    said = []
    if d and d.get('x_units') != 'keV':
        for key, at in EV_FROM.items():
            v = d.get(key)
            if v is None or (isinstance(v, (list, tuple)) and not len(v)):
                continue
            try:
                vals = [float(t) for t in (v if isinstance(v, (list, tuple)) else [v])]
            except (TypeError, ValueError):
                continue
            if any(abs(t) >= at for t in vals):
                new = [t / 1000.0 for t in vals]
                d[key] = new if isinstance(v, (list, tuple)) else new[0]
                said.append('%s %s' % (key.replace('_', ' ').replace('fwhm', 'fixed FWHM'),
                                       ', '.join('%g' % t for t in vals)))
    o = peaks.options_from_dict(d, default)
    return o, (('the Fit options\' %s were saved before the dialog read eV (2026-12-08) and are read as eV'
                % '; '.join(said)) if said else '')


def experiment_type(pars):
    """(experiment type, why) of the selected spectra (header parameters ``pars``) for the recommender's table
    (fitbench phase 6): 'single_spectrum' for one spectrum; 'xfntr' when their Qz (p['Q'][2], as the list shows it)
    takes at least fluorescence.XFNTR_MIN_LEVELS (3) distinct levels, readbacks within fluorescence.QZ_LEVEL_STEP
    (5e-4 1/A) of each other being one level (fluorescence.qz_levels); else 'time_series'. A Qz that is not known (a
    NaN, or none in the parameters) gives 'time_series', and says so."""
    if len(pars) == 1:
        return 'single_spectrum', 'one spectrum selected'
    try:
        qz = [float(p['Q'][2]) for p in pars]
    except (KeyError, IndexError, TypeError, ValueError):
        return 'time_series', '%d spectra; their Qz is not known, so taken as a series at one Qz' % len(pars)
    bad = sum(not np.isfinite(q) for q in qz)
    if bad:
        return 'time_series', ('%d spectra; the Qz of %d of them is not known (not a number), so taken as a series '
                               'in time' % (len(pars), bad))
    levels = fluorescence.qz_levels(qz)
    if len(levels) >= fluorescence.XFNTR_MIN_LEVELS:
        return 'xfntr', '%d spectra at %d Qz levels, %.4g to %.4g 1/A: an XFNTR curve' % (
            len(pars), len(levels), min(qz), max(qz))
    return 'time_series', '%d spectra at %s (%s 1/A; readbacks within %.0e 1/A are one level): a series in time' % (
        len(pars), 'one Qz' if len(levels) == 1 else '%d Qz levels' % len(levels),
        ', '.join('%.4g' % v for v in levels), fluorescence.QZ_LEVEL_STEP)


BEAM_AGREE_KEV = 0.05      #: an #Energy and its scan's wavelength this close agree, and nothing is checked (#658)
BEAM_MOVES_KEV = 1e-3      #: an #Energy spanning more than this (1 eV) over its scan follows the beam: an energy scan
SCATTER_HALF_KEV = 0.15    #: scatter_seen's window, either side of a candidate beam energy
SCATTER_GAP_KEV = 0.35     #: where scatter_seen's band above the candidate starts (it is 2 SCATTER_HALF_KEV wide)
SCATTER_RATIO = 5.0        #: the window's counts per channel over the band's, above which the peak is seen
SCATTER_MIN_COUNTS = 25.0  #: and the fewest counts in the window


def _positive(v):
    """``v`` as a float where it is a positive number, else None."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def energy_moves(energies):
    """Whether a scan's #Energy values (keV; None, 0 or NaN where not known) span more than BEAM_MOVES_KEV: an energy
    scan, whose #Energy follows the beam point by point (#658: its SPEC ``#W`` is the energy before the scan)."""
    es = [v for v in (_positive(e) for e in energies) if v is not None]
    return bool(es) and max(es) - min(es) > BEAM_MOVES_KEV


def spectrum_part(data, par):
    """One spectrum as scatter_seen takes it, from the parser's (Data, Par): (its counts, its ``#@CALIB`` as the file
    gives it, its first channel)."""
    return data.get('Vortex', ()), par.get('Calib', (0.0, 1.0, 0.0)), fluorescence.first_channel(par)


def scatter_seen(parts, kev):
    """Whether the scatter (elastic) peak is seen at ``kev`` (#658): over ``parts``, at least SCATTER_MIN_COUNTS
    counts within ±SCATTER_HALF_KEV of it, and their mean per channel more than SCATTER_RATIO times that of the band
    from SCATTER_GAP_KEV to SCATTER_GAP_KEV + 2 SCATTER_HALF_KEV above it. The scatter peak is the highest-energy peak
    the beam makes: nothing but pile-up sits above it, so the band above a true beam energy is nearly empty, while at
    a wrong one the window sits on the background, or on a line with more below and beside it. ``parts``: (counts,
    calibration as the file gives it, eV or keV, first channel) of one spectrum, or of each element of one point (the
    windows taken on each element's own axis, the counts added)."""
    win = nwin = up = nup = 0.0
    for counts, cal, first in parts:
        y = np.asarray(counts, float)
        if y.size == 0:
            continue
        try:
            a, b, c = fluorescence.kev_calibration(cal)
        except (TypeError, ValueError):
            continue
        ch = np.arange(y.size, dtype=float) + first
        x = a + b * ch + c * ch * ch
        w = np.abs(x - kev) <= SCATTER_HALF_KEV
        u = (x >= kev + SCATTER_GAP_KEV) & (x <= kev + SCATTER_GAP_KEV + 2 * SCATTER_HALF_KEV)
        win, nwin, up, nup = win + y[w].sum(), nwin + w.sum(), up + y[u].sum(), nup + u.sum()
    if nwin == 0 or nup == 0 or win < SCATTER_MIN_COUNTS:
        return False
    return bool(win / nwin > SCATTER_RATIO * up / nup)


def beam_of(energy, wavelength, parts=None, moving=False):
    """One spectrum's beam energy (keV, or None) and how it was decided (#658), from its file's ``#Energy``
    ``energy`` (keV) and its scan's ``wavelength`` (Å), each None (or not positive) where not known. Neither source
    is always right: in an energy scan the #Energy follows the beam and the wavelength is the energy before the scan,
    while some files write a stale #Energy (the same wrong value at every point) in a scan at one energy. So:

    - one of them known: that one ('energy', 'wavelength');
    - the two within BEAM_AGREE_KEV, or the #Energy ``moving`` over the scan (energy_moves), or no ``parts`` to look
      at: the #Energy ('energy'), as before #658;
    - else the higher of the two at which the spectrum's scatter peak is seen (scatter_seen; a lower one where both
      are seen sits on a line below the beam): the #Energy ('energy') or the wavelength's ('scatter');
    - seen at neither: the #Energy, kept ('neither').

    ``parts``: scatter_seen's, or a function of no arguments that returns them (called only when needed)."""
    from .absorbers import energy_kev
    m = _positive(energy)
    wl = _positive(wavelength)
    w = energy_kev(wl) if wl is not None else None
    if m is None:
        return (w, 'wavelength') if w is not None else (None, '')
    if w is None or abs(m - w) <= BEAM_AGREE_KEV or moving or parts is None:
        return m, 'energy'
    got = parts() if callable(parts) else parts
    seen = [v for v in (m, w) if scatter_seen(got, v)]
    if not seen:
        return m, 'neither'
    return (m, 'energy') if max(seen) == m else (w, 'scatter')


def beam_energy(energies, wavelengths, parts=None, moving=None):
    """The beam energy (keV) for the line markers and for Fit lines (#459: the detector's width measured from the
    run's elastic peak), and where it was read: ``energies``, each selected spectrum's #Energy (None where it has
    none), the first positive one; else ``wavelengths``, (scan, Å or None) of the selected spectra's scans in order,
    the first positive one; (None, '') when neither is known. With ``parts`` (a function of the selected spectrum's
    index that returns scatter_seen's parts) the first spectrum with an #Energy is decided by beam_of, with its scan's
    wavelength and ``moving`` (per selected spectrum, energy_moves of its scan; default False), so that a stale
    #Energy gives way to the wavelength where the scatter peak says so (#658)."""
    from .absorbers import energy_kev
    es = [(i, float(e)) for i, e in enumerate(energies) if isinstance(e, (int, float)) and e > 0]
    if es:
        vals = [e for _i, e in es]
        spread = (', the selection spans %.3f-%.3f keV' % (min(vals), max(vals))
                  if max(vals) - min(vals) > 1e-3 else '')
        i, e0 = es[0]
        if parts is not None and i < len(wavelengths):
            scan, wl = wavelengths[i]
            kev, how = beam_of(e0, wl, lambda: parts(i), bool(moving[i]) if moving is not None else False)
            if how == 'scatter':
                return kev, ('from the wavelength of scan %s: the scatter peak is there, not at the #Energy of the '
                             'first selected spectrum (%.4g keV)' % (scan, e0))
            if how == 'neither':
                return e0, ('#Energy of the first selected spectrum (scan %s\'s wavelength gives %.4g keV; the '
                            'scatter peak is seen at neither)' % (scan, energy_kev(float(wl)))) + spread
        return e0, '#Energy of the first selected spectrum' + spread
    for scan, wl in wavelengths:
        if isinstance(wl, (int, float)) and wl > 0:
            return energy_kev(wl), 'from the wavelength of scan %s' % scan
    return None, ''


def run_width_why(meas, beam, energies):
    """Why Fit lines did not measure the detector's width from the run (#459), in the window's words: the core's
    reason (``meas['why']``), except where the elastic peak was found at the edge of its search and the selected
    spectra's #Energy spans more than 1 eV. Then the cause is the beam moving across the selection (an energy scan),
    which smears the elastic peak on the series' sum, not a calibration that is off, as the core's reason says
    (gidder, 2026-12-08, on #531's real energy scans). Words only: what was measured or used is not changed."""
    why = (meas or {}).get('why') or 'not used'
    es = [float(e) for e in energies if isinstance(e, (int, float)) and e > 0]
    centre = (meas or {}).get('centre')
    if not es or beam is None or centre is None or max(es) - min(es) <= 1e-3:
        return why
    if fluorescence.ELASTIC_SEARCH_KEV - abs(centre - beam) > fluorescence.ELASTIC_CENTRE_EDGE:
        return why
    return ('the beam energy changes across the selection (%.4g to %.4g keV), so the elastic peak moves across the '
            'series\' sum, and the fit found it at the edge of its search, %+.3g keV from the first spectrum\'s '
            '%.4g keV; select one energy to measure the width, or %s'
            % (min(es), max(es), centre - beam, beam, fluorescence.SET_NOISE))


def raw_width_check(datas, par):
    """(message, result) of the channel-width test (lss_core.experiment.width_check, #458) on the raw counts
    (``'Vortex'``) of ``datas``, each spectrum's MCA data dict, the channels numbered from ``par``'s first; ('', None),
    the test not made, when a spectrum has no raw counts. One rule for the window's ``mcaWidthCheck`` and the
    experiment layout's Fit lines (M14 of part 2's final review: the page did not skip the test, and failed)."""
    from .experiment import width_check
    try:
        raws = [d['Vortex'] for d in datas]
    except (KeyError, TypeError):                       # no raw counts
        return '', None
    return width_check(raws, par)


def noise_words(both):
    """Fit lines' words in the command (and so in the files' header) for the detector noise it used (#459):
    measured from the run, or assumed where the run's elastic peak was tried and gave no width; '' where it was not
    tried (no beam energy, or the noise set), as before #459."""
    noise = both.get('noise') or {}
    if noise.get('source') == 'run':
        return ', detector noise %.3g keV from the run\'s elastic peak' % noise['kev']
    if noise.get('measured') is not None:
        return ', detector noise %.3g keV assumed (not measured from the run)' % noise.get('kev', 0.0)
    return ''


# ---- the Sum's rates for the held width's law in the rate (#739, width law C; the owner, 2026-12-20, "C law looks
# best"; main man's ruling of 2026-12-21: the window, the Experiment layout and a recipe's remake fit with the same
# rates). Each spectrum's rate is its summed elements' rates weighted by their counts (card s111 (4): the Sum widens
# as each element at its own rate), the counts per second as the files hold them (``pileup.element_rates``, the rates
# the pile-up correction reads: the window's and the layout's are then the same numbers; ``ElementSpectra.rate`` takes
# the dead-time factor out, about 1 % lower, and card s111's files had no factor other than 1).
def element_rows(ents, elements=None):
    """Per spectrum its summed elements' rates (counts per second, NaN where an element is absent;
    ``pileup.element_rates``), None where it has no per-element data, from ``ents`` (per spectrum its
    (ElementSpectra, point), None where it has none: the window's mcaPileupEnts). ``elements``: the elements summed
    (None: all), as the pile-up correction takes them. Each file's rates are read once."""
    from . import pileup as pileup_mod
    kept, rows = {}, []
    for x in list(ents or []):
        if x is None:
            rows.append(None)
            continue
        es, p = x
        if id(es) not in kept:
            kept[id(es)] = pileup_mod.element_rates(es, elements)
        rows.append(kept[id(es)][p])
    return rows


def result_rates(flu):
    """The per-element rates of the Experiment layout's ``flu`` (a FluorescenceResult made by Experiment.fluorescence:
    its ``rate_source``, the rates the pile-up correction reads), points x elements, counts per second; None where it
    has none, they do not match its spectra, or its MCA files cannot be read so (the fit is then as without rates)."""
    src = getattr(flu, 'rate_source', None)
    if src is None:
        return None
    try:
        rates = np.asarray(src()[0], float)
    except (OSError, ValueError):
        return None
    return rates if rates.ndim == 2 and len(rates) == len(flu.spectra) else None


def sum_law(rows):
    """The Sum's rates for the law in the rate from ``rows`` (per spectrum its summed elements' rates, counts per
    second, NaN where absent; None for a spectrum with none: ``element_rows``, ``result_rates``): dict(rates=each
    spectrum's rate, its elements' weighted by their counts (sum r^2 / sum r over the elements with a rate; NaN where
    none, which the fit gives the series' median), n_elements=the most elements with a rate at a point), or None where
    no spectrum has a rate, or no point more than one element: the window reads no per-element rates from a
    single-element detector's files (its mcaPileupEnts), so a single element is fitted without them everywhere (the
    window, the Experiment layout, a recipe's remake), at the noise as it is."""
    if rows is None:
        return None
    rates, n = [], 0
    for r in rows:
        r = np.asarray([] if r is None else r, float).ravel()
        r = r[np.isfinite(r) & (r >= 0)]
        n = max(n, len(r))
        s = float(np.sum(r))
        rates.append(float(np.sum(r * r)) / s if s > 0 else float('nan'))
    if n < 2 or not np.isfinite(rates).any():
        return None
    return dict(rates=rates, n_elements=int(n))


def law_keywords(law):
    """``fit_line_series``' ``rates`` and ``n_elements`` from ``sum_law``'s dict, {} where it is None."""
    if not law:
        return {}
    return dict(rates=[float(v) for v in law['rates']], n_elements=int(law['n_elements']))


def result_law(flu):
    """``sum_law`` of the Experiment layout's ``flu`` (``result_rates``), or None."""
    rates = result_rates(flu)
    return None if rates is None else sum_law(list(rates))


def law_words(law):
    """Fit lines' words in the command for the rates the fit had for the width's law in the rate (#739, width law C:
    the line test's expected width, and any width it holds), '' where none."""
    if not law:
        return ''
    r = np.asarray(law['rates'], float) / 1e6
    r = r[np.isfinite(r)]
    return (", the count rates for the width's law in the rate: the elements' %.3g to %.3g Mcps (%d elements)"
            % (float(r.min()), float(r.max()), int(law['n_elements'])))


# Fit lines' words in the command where the law's switch is off and the law could have moved the fit (Plan.law_acts;
# #739, the owner's switch of 2026-12-21)
LAW_OFF_WORDS = ', the width held as before the law in the rate (Line width follows the count rate: off)'


@dataclasses.dataclass
class Plan:
    """What Fit lines fits and how, decided before the fit (``plan``)."""
    data: list                    # the spectra in keV, (N, 3): energy, value, σ
    options: object               # peaks.FitOptions as fitted (the range typed, centres outside it left out)
    fit: dict                     # poisson, detector_width, strip_escapes
    line_opts: dict               # line_options(...)
    noise_set: bool
    beam_kev: object              # keV or None
    beam_from: str
    recommended: bool
    kind: str = ''                # the recommender's experiment type and why ('' when not recommended)
    kind_why: str = ''
    k: float = 1000.0             # the unit typed per keV (1000: eV; 1: channels)
    unit: str = 'eV'
    pileup: object = None         # the pile-up correction to apply after the fit (pileup_for, #421), or None: off
    notices: list = dataclasses.field(default_factory=list)      # (text, level) said before the fit
    elements_extra: dict = dataclasses.field(default_factory=dict)   # the per-element fits' preset options (#636)
    preset: object = None         # the MCA fit preset (mcapresets, a dict) the fit was made under, or None (#636)
    escape: object = None         # #548: the scan's escape scale (scan_escape's dict), or None where none was fitted
    beams: object = None          # each spectrum's beam energy (keV, NaN where not known), or None: none known. The
    #                               reader's gate on the held scatter takes them (engine_options, after #809)
    law: object = None            # #739 width law C: the Sum's rates (sum_law's dict), or None: none given (or the
    #                               method from the conditions, which chooses its own, or the switch off); the fit's
    #                               keywords law_kwargs
    width_law: bool = True        # #739 width law C's switch, "Line width follows the count rate" (the preset's
    #                               width.rate_law; the owner, 2026-12-21: optional, on by default). False: every
    #                               width held as before the law (law_kwargs: fit_line_series' width_law=False)
    rates_unused: bool = False    # the switch off where the Sum had rates for the law (the window's words say so)

    def job(self):
        """The procjob function that fits: the recommender's or the reader's fit."""
        return procjob.fit_line_series_recommended if self.recommended else procjob.fit_line_series

    def engine_options(self):
        """The one entry's options (``fitcore.model``, #739 step 9: a ``presets.PresetOptions``) for this plan: the
        preset's (``presets.to_options``: its fit section, its words, its per-element options), with the sum's fit
        exactly as the plan decided it (the options, the width, the noise, the escape, the weights and the preset's
        Fit lines keywords: ``Plan.kwargs``' values), so that under 'two-models' ``model.fit_sum`` is the fit
        ``job()`` makes with ``kwargs()``, bit for bit. Without a preset: 'two-models', the main result the sum's.
        Made once per plan and kept (the review's M4: one ``to_options`` per Fit lines).

        The elements' part and the words are the per-element fit's (``mcaelements_fit.gated_options`` on
        ``elements_options(self, None, self.beams)``): the preset behind the reader's gate on the held scatter, with
        the points' beams (``beams``), as the elements' own fit makes them. So the words say what the gate decided on
        this scan, not that the beams are unknown; and under 'per-element' with no elements given (the sum alone),
        where the engine fits with these options, the scatter is held where the gate holds it, as with the elements
        (after #809)."""
        kept = self.__dict__.get('_engine')
        if kept is not None:
            return kept
        from .fitcore import presets as fit_presets
        from .fitcore.elements import ElementsOptions
        if self.preset:
            from . import mcaelements_fit
            po = fit_presets.to_options(self.preset, line_options=self.options)
            eo, words = mcaelements_fit.gated_options(elements_options(self, None, self.beams), len(self.data))
            eo = dataclasses.replace(eo, width_law=bool(self.width_law))    # #739: the plan's switch, the preset's
            po = po._replace(elements=eo, words=words)
        else:
            po = fit_presets.PresetOptions({}, ElementsOptions(line_options=self.options), [],
                                           {'model': 'two-models', 'main': 'sum'}, {}, {})
        f = self.fit
        sum_kw = dict(options=self.options, detector_width=f['detector_width'], noise_kev=self.line_opts['noise_kev'],
                      strip_escapes=f['strip_escapes'], **self.law_kwargs())
        extra = dict(po.extra, poisson=bool(f['poisson']), target=f.get('target'),
                     **{k: f.get(k, d) for k, d in PRESET_FIT_DEFAULTS.items()})
        self.__dict__['_engine'] = po._replace(sum=sum_kw, extra=extra)
        return self.__dict__['_engine']

    def fits_elements_first(self):
        """True where the preset's model fits the elements in the one entry's first half ('per-element' and
        'fit-lines'; ``fitcore.model``), so that they are passed to it (``engine_kwargs``); False under 'two-models'
        (every built-in) or without a preset."""
        if not self.preset:
            return False
        from .fitcore import presets as fit_presets
        return fit_presets.validate(self.preset)[0]['fit']['model'] != 'two-models'

    def engine_kwargs(self, live=False, spectra=None, element_options=None):
        """``job()``'s keywords after (data, options) through the one entry (procjob's ``po``): the entry's options
        (``engine_options``) and ``model.fit_sum``'s keywords, the values ``kwargs`` passes. ``spectra`` and
        ``element_options`` (``elements_options``): the elements, which the preset's model fits in the first half
        under 'per-element' and 'fit-lines' (passed only there)."""
        po = self.engine_options()
        kw = dict(po=po, live=bool(live), beam_kev=self.beam_kev, noise_set=self.noise_set,
                  escape_scale=float(self.fit.get('escape_scale', 1.0)), recommend=bool(self.recommended),
                  experiment_type=self.kind)
        if kw['live']:          # #743: each point's LivePoint corrected as the landing corrects it (procjob)
            kw['pileup'] = self.pileup
        if po.fit.get('model', 'two-models') != 'two-models':
            kw.update(spectra=spectra, element_options=element_options)
        return kw

    def law_kwargs(self):
        """The Sum's rates for width law C (#739): ``fit_line_series``' ``rates`` and ``n_elements`` where the plan
        has them (``law``), else none: the fit as without rates; with the law's switch off (``width_law``),
        ``width_law=False`` alone: every width held as before the law."""
        return law_keywords(self.law) if self.width_law else dict(width_law=False)

    def law_acts(self):
        """True where width law C (#739) can move this fit: the Sum has rates for it, or the width is the detector's
        (on a series the law holds the series' own width). Elsewhere the switch changes nothing, so neither the
        recipe nor the window's text names it."""
        return bool(self.law) or self.rates_unused or self.fit.get('detector_width') is True

    def kwargs(self, live=False):
        """``job()``'s keywords after (data, options), as the window passed them. ``live``: each fit emitted as it
        is made (the reader's fit only; the result does not depend on it). The Sum's rates (``law_kwargs``) go to the
        reader's fit only: the method from the conditions chooses its own widths."""
        if self.recommended:
            return dict(noise_kev=self.line_opts['noise_kev'], beam_kev=self.beam_kev, experiment_type=self.kind,
                        noise_set=self.noise_set, **{k: v for k, v in self.fit.items() if k not in NOT_RECOMMENDED})
        return dict(noise_kev=self.line_opts['noise_kev'], noise_set=self.noise_set, beam_kev=self.beam_kev,
                    live=bool(live), **self.fit, **self.law_kwargs())


def plan(data, pars, options, typed_range='', k=1000.0, unit='eV', line_opts=None, poisson=True, beam=(None, ''),
         recommended=False, width=('', None), elements_extra=None, preset=None, pileup=None, beams=None,
         rate_ents=None, rate_elements=None, element_rates=None):
    """The decisions of Fit lines before the fit, for spectra ``data`` (keV) with header parameters ``pars``: raises
    Refused when they do not share one energy axis; else a Plan, its ``notices`` the #@CHANN check (#408), the
    channel-width check (``width``: (what width_check said, its result), #458) and a centre the options name
    outside the range. ``options``: the Fit options (keV); ``typed_range``: the Range as typed, 'lo:hi' in the
    unit (``k`` per keV), used when the options give none; ``line_opts``: line_options(...); ``beam``: (keV,
    whence) from beam_energy; ``recommended``: the method from the conditions (#485); ``elements_extra``: the per-element
    fits' options from the window's preset, ``{'preset': p}`` (mcapresets.to_legacy(...)[2], #636);
    ``preset``: that preset itself (a dict), kept on the plan so that the command, the recipe and the files name it.
    ``beams``: each spectrum's beam energy (keV, NaN where not known; ``pars_beams`` with the scans' wavelengths, as
    the window and the Experiment layout read them), which the reader's gate on the held scatter takes
    (``Plan.engine_options``); None: ``pars_beams(pars)``, the files' #Energy.

    The Sum's rates for the held widths' law in the rate (#739, width law C: ``sum_law``, kept as ``Plan.law``):
    ``rate_ents``, per spectrum its (ElementSpectra, point), None where it has none (the window's mcaPileupEnts), with
    ``rate_elements`` the elements summed (None: all); or ``element_rates``, points x elements (the Experiment
    layout's, ``result_rates``). Neither, or the method from the conditions: no rates, the fit as without them.

    The preset's Fit setup rows (#738 A1b, ``fitcore.presets.to_options``' ``extra`` and ``window``) act here: a
    pinned range or centres replace the options' own; the family's lines at the window's edge, the fallback, the
    limits when refused and the noise from the elastic go to the fit (the recommender's fit chooses those itself, and
    a notice says so); the escape at Reed and Ware's fraction skips the scan's own scale. A pinned Target (#738 A2,
    ``fitcore.target``) is the family of the noise mask, of the family's lines at the window's edge and of the scan's
    escape scale's edge, with no guess made; where the selected spectra do not cross its edge, or its main line is
    outside the range, a notice says so and the fit goes on with it. Data weights and the method
    from the conditions are used where the preset or the window (its preferences, ``poisson`` and ``recommended``)
    asks for them, until the Fit setup tab is their one home (#738's B1)."""
    if any(len(d) != len(data[0]) or not np.allclose(d[:, 0], data[0][:, 0]) for d in data):
        raise Refused(DIFFERENT_AXES)
    po = None
    guessed = ''
    if preset:
        from .fitcore import presets as fit_presets
        po = fit_presets.to_options(preset, line_options=options)      # no beam: the scatter is the elements' fit's
        fo = po.sum['options']
        fam_mode = fit_presets.validate(preset)[0]['family']['mode']
        b_fam = beam[0]
        if fam_mode == 'window' and beams is not None:  # 'window': the points' median beam, as the per-element fit
            bb = np.asarray(beams, float).ravel()        # guesses it (presets.to_options), so both fit one family
            bb = bb[np.isfinite(bb)]
            if len(bb) and np.median(bb) < 200.0:
                b_fam = float(np.median(bb))
        if (po.window and fam_mode in ('edge', 'window') and b_fam
                and po.extra.get('target') is None):         # #738 A2: a pinned Target is the family, no guess
            fam = fluorescence.guess_family(fo.centres[0] if fo.centres else None, b_fam)
            if fam and fam_mode == 'edge':
                po = po._replace(extra=dict(po.extra, family=fam),
                                 words=[w for w in po.words if not w.startswith("the family's lines")])
                guessed = ("Fit lines: the family's lines at the window's edge: %s, the family guessed from the line "
                           "asked for." % fam)
            elif fam:                   # #739 (c): 'window' (every built-in's) places the family's groups in the Sum
                po = fit_presets.to_options(preset, line_options=options, family=fam)   # where the sum shows them
                fo = po.sum['options']
                guessed = ("Fit lines: the family's lines: %s, the family guessed from the line asked for, its groups "
                           "placed where the series' sum shows them." % fam)
        options = dataclasses.replace(options, x_range=fo.x_range, centres=fo.centres)
        poisson = bool(poisson) and po.extra['poisson']
        recommended = bool(recommended) or bool(po.window['statistics.recommend'])
    # pileup: the pile-up correction (pileup_for(...)[0], one point per spectrum, #421) applied after the fit, or None
    if pileup is not None and len(pileup.sum_factor) != len(data):
        raise ValueError('pileup: %d points for %d spectra' % (len(pileup.sum_factor), len(data)))
    lopt = line_opts if line_opts is not None else line_options({})
    notices = []
    chann = mca_checks.chann_series(list(pars), [len(d) for d in data])     # #408
    if chann:
        notices.append(('Fit lines: ' + chann, 'warning'))
    said, result = width
    if said:
        # a refusal is a check not made, not a fault of the fit: said as information (owner, 2026-12-08: "What is
        # the channel-width warning and why do I care?")
        refused = bool((result or {}).get('refused'))
        notices.append(('Fit lines: ' + (WIDTH_SKIPPED if refused else said), 'info' if refused else 'warning'))
    o = options
    if o.x_range is None:
        try:
            lo, hi = (float(t) / k for t in str(typed_range).split(':'))     # typed in the tab's unit
            o = dataclasses.replace(o, x_range=(lo, hi))
        except ValueError:
            pass
    if o.centres and o.x_range is not None:
        # a line the Fit options name outside the range has nothing to fit there: before #739 step 9b (Fit lines
        # on the one engine) the fit refused every spectrum, and since the engine gives the area at the asked
        # energy, flagged (the owner, 2026-12-08: a centre restored from the workbook for another line). This
        # fit still leaves it out and finds the line in the range, as with no centre; the options keep it
        lo, hi = min(o.x_range), max(o.x_range)
        out = [c for c in o.centres if not lo <= c <= hi]
        if out:
            o = dataclasses.replace(o, centres=tuple(c for c in o.centres if lo <= c <= hi))
            notices.append((
                'Fit lines: the Fit options name a line at %s, outside %s %g:%g %s; this fit leaves it out and %s. '
                'Fit options... keeps it: clear the Centres there, or set the range around the line.'
                % (', '.join('%g %s' % (c * k, unit) for c in out),
                   'the Fit options\' energy range' if options.x_range is not None else 'the Range',
                   lo * k, hi * k, unit, 'fits the lines named inside it' if o.centres else
                   'finds the line in the range itself'), 'warning'))
    fit = dict(poisson=bool(poisson), detector_width=lopt['detector_width'], strip_escapes=lopt['strip_escape'])
    if po is not None:                     # the preset's fit keywords, named only where they differ (#738 A1b)
        asked = {k: po.extra[k] for k in PRESET_FIT_DEFAULTS if po.extra[k] != PRESET_FIT_DEFAULTS[k]}
        fit.update(asked)
        if asked and recommended:
            notices.append(('Fit lines: the method from the conditions chooses its own %s; the preset\'s are not used.'
                            % ', '.join(k.replace('_', ' ') for k in asked), 'info'))
        for w in po.words:
            if w.startswith(("the family's lines", 'peaks.centres_kev', 'window.range_kev', 'the escape:')):
                notices.append(('Fit lines: ' + w + '.', 'info'))
        if guessed:
            notices.append((guessed, 'info'))
    tgt = po.extra.get('target') if po is not None else None
    if tgt:                                   # #738 A2: Target's data checks, on the spectra and range as fitted
        fit['target'] = tgt                   # every path takes it, the recommender's fit too
        notices += [('Fit lines: %s; fitted with it.' % w, 'warning')
                    for w in fit_targets.checks(tgt, pars_beams(list(pars)), o.x_range)]
    reed_ware = po is not None and po.window['escape.scale'] == 'reed-ware'
    escape = None if reed_ware else scan_escape(data, pars, o, lopt['strip_escape'],     # #548 part 2: the scan's
                                                target=tgt)                              # own
    if escape is not None:
        if escape['used']:
            fit['escape_scale'] = escape['scale']
        notices.append(('Fit lines: the Si escape: %s.' % escape['why'], 'info'))
    kind = kind_why = ''
    if recommended:
        kind, kind_why = experiment_type(pars)
    rows = (list(np.asarray(element_rates, float)) if element_rates is not None else
            element_rows(rate_ents, rate_elements) if rate_ents is not None else None)
    law = None if recommended or rows is None or len(rows) != len(data) else sum_law(rows)
    on = True if po is None else bool(po.extra.get('width_law', True))     # #739: the law's switch (the preset's)
    return Plan(data=[np.asarray(d, float) for d in data], options=o, fit=fit, line_opts=lopt,
                law=law if on else None, width_law=on, rates_unused=bool(law) and not on,
                pileup=pileup,
                noise_set=bool(noise_set(lopt)), beam_kev=beam[0], beam_from=beam[1], recommended=bool(recommended),
                kind=kind, kind_why=kind_why, k=float(k), unit=unit, notices=notices,
                elements_extra=dict(elements_extra or {}), preset=copy.deepcopy(preset) if preset else None,
                escape=escape, beams=[float(b) for b in (beams if beams is not None else pars_beams(list(pars)))])


def scan_escape(data, pars, options, strip_escape, target=None):
    """#548 part 2, the owner's rule (2026-12-09, by menu on the private card s29): an energy scan's own Si escape
    scale, fitted where the escape is alone below the edge and held along the scan (``fluorescence.escape_scale``),
    for spectra ``data`` (keV) with header parameters ``pars`` (each one's ``#Energy``, ``pars_beams``) and the Fit
    options ``options`` (the line asked for and the range give the edge: ``mcaelements_fit.edge_crossed``, the
    per-element fits' rule). None where the escape is not stripped (``strip_escape`` 'none' or 'fit'), a beam energy
    is missing, or the spectra cross no edge whose main line is in the range: a fixed beam keeps Reed's fraction, its
    numbers and words as before. Else ``escape_scale``'s dict (its scale 1.0, Reed's, where too few points lie below
    the edge or the fit is unsure; ``why`` says which) with 'edge' (family, edge keV, main line keV). ``target``: a
    pinned Target's family (#738 A2): its edge, where the spectra cross it, in place of ``edge_crossed``'s guess."""
    if escape_key(strip_escape) not in ('strip', 'auto') or not len(data):
        return None
    beams = np.asarray(pars_beams(list(pars)), float)
    if len(beams) != len(data) or not np.all(np.isfinite(beams)):
        return None
    if target:
        hit = fit_targets.crossed(beams, target)
    else:
        from . import mcaelements_fit
        hit = mcaelements_fit.edge_crossed(beams, mcaelements_fit.centre_of(options), getattr(options, 'x_range', None))
    if hit is None:
        return None
    out = fluorescence.escape_scale(data, beams, hit[1])
    out['edge'] = hit
    return out


def run(plan, progress=None, spectra=None, element_options=None):
    """Fit ``plan`` in a process of its own (lss_core.procjob.start; a thread when worker processes are off): the
    same function the window runs, on the same data, through the one entry's first half (``model.fit_sum``, #739
    step 9; ``Plan.engine_kwargs``: ``spectra`` and ``element_options`` where the preset's model fits the elements
    there). ``progress``: an lss_core.progress.Progress whose cancel stops it (raises Cancelled). Returns
    fit_line_series' dict (the entry's: 'main' named by ``run_elements`` or ``name_main``); raises
    procjob.JobFailed when the process failed, or one of ``FAILURES``."""
    task = procjob.start(plan.job(), (plan.data, plan.options),
                         plan.engine_kwargs(live=False, spectra=spectra, element_options=element_options),
                         label='Fit lines', progress=progress)
    return task.get()


def failure_text(plan, exc):
    """What Fit lines says when the fit raised ``exc``: the process failed (procjob.JobFailed, a RuntimeError, so
    tested first), or no fit in the range (a range with no line in it makes the fit raise: an SVD that did not
    converge; #353)."""
    if isinstance(exc, procjob.JobFailed):
        return 'Fit lines: the fitting process failed (%s); the fits and plots are as they were.' % exc
    x = plan.data[0][:, 0]
    lo, hi = plan.options.x_range if plan.options.x_range is not None else (float(x.min()), float(x.max()))
    return ('Fit lines: no fit in the range %.6g:%.6g (%s). Is the line inside the Range (eV)?'
            % (lo * plan.k, hi * plan.k, str(exc).split('\n')[0][:80]))


# ---- the live display's points (#743, the owner's answers of 2026-12-20: every display fills in point by point) ----

@dataclasses.dataclass
class LivePoint:
    """One point of a Fit lines run as its job makes it (#743), sent to the window as ``('point', k, LivePoint)``
    (``procjob.fit_line_series`` and ``procjob.fit_elements_job`` with ``live``). It pickles: a job in a process of
    its own sends it. Its numbers are the landed result's at point k, to the bit
    (``tests/test_fit_lines_live_points.py``):
    - ``sum`` is row k of ``outcome``'s rows;
    - ``each``, ``combined`` and ``total`` are row k of ``elements_rows``' ElementsData;
    - both carry the plan's pile-up correction.
    It shows progress only: nothing is saved from it."""
    k: int
    stage: str                      # 'sum' (the first job) or 'elements' (the second, under 'two-models')
    fit: object = None              # the sum's FitResult at k (Fit lines' own; the engine's sum under the other models)
    sum: tuple = None               # (I, dI, I_xeray, dI_xeray) of row k as outcome has it; None in the elements stage
    each: dict = None               # {element: (I, dI)} at k as elements_rows makes them; None: no element in this job
    combined: tuple = None          # Combined's (I, dI) at k, likewise
    results: dict = None            # {element: its FitResult at k, or None where absent}, for drawing
    words: dict = None              # {element: [the fit code's words at k]}, as from_fitcore's flags[e]['words'][k]
    free_sum: object = None         # the engine's free fit of the sum at k (ElementsFit.total_results[k])
    total: tuple = None             # (I, dI) of that free fit over the sum's channel width, pile-up applied
    cost: float = float('nan')      # the summing cost at k (from_fitcore's)


def method_words(method):
    """A method the recommender tries (its ``on_method``; #743 (d)) in plain words for the live display: 'default'
    is the reader's fit as set; another is the rule table's label for it, else its id."""
    if method == 'default':
        return "the reader's fit as set"
    try:
        from .fitcore import fluorescence
        label = (fluorescence.read_rules().get('labels') or {}).get(method)
    except Exception:                    # noqa: BLE001 (words for a display only: the id says it)
        label = None
    return str(label or method)


class LiveRows:
    """Makes each point's ``LivePoint`` in the job (#743), by the landing's rules:
    - the sum's row as ``outcome`` makes it: line ``j`` 0 over the channel width ``step``, XeRay's beside, each
      times the spectrum's pile-up factor (``pileup.correct_rows``);
    - the elements as ``mcaelements_fit.from_fitcore`` makes them: each over its own channel width, Combined by
      ``mcaelements_fit.combined_at``;
    - then each element times its own pile-up factor (``pileup.correct_elements_fit``).

    It keeps the elements' numbers of the points so far. The correction then runs on arrays of the series' length, as
    the landing's does, and its sum over the elements adds in the same order (numpy adds a lone column in another
    order).

    ``data``: the sum's spectra (the plan's). ``spectra``: {element: [spectrum per point]} where this job fits the
    elements, else None. ``pileup``: the plan's correction, or None."""

    def __init__(self, data, spectra=None, pileup=None):
        from . import mcaelements_fit
        x = np.asarray(data[0], float)[:, 0]
        self.step = float(np.median(np.abs(np.diff(x))))     # fit_line_series' and model._sum_of's 'step'
        self.P = len(data)
        self.pileup = pileup
        self.xeray = [None] * self.P
        self.elements, lists = mcaelements_fit._lists_of(spectra or {}, self.P)
        self.steps = {e: np.array([mcaelements_fit._step(d) for d in lst]) for e, lst in zip(self.elements, lists)}
        E = len(self.elements)
        self._I = np.full((E, self.P), np.nan)
        self._dI, self._st, self._aerr = self._I.copy(), self._I.copy(), self._I.copy()
        self._cI = np.full(self.P, np.nan)
        self._cdI = self._cI.copy()

    def on_xeray(self, k, fit):
        """XeRay's fit of spectrum k, made before its line fit (both models fit every XeRay first)."""
        self.xeray[k] = fit

    def sum_values(self, k, fit):
        """(I, dI, I_xeray, dI_xeray) of row k as ``outcome`` makes it from the sum's fit ``fit`` at k."""
        nan = float('nan')
        ok = fit is not None and bool(getattr(fit, 'peaks', None))
        fi, fe = (fit.peaks[0].area / self.step, fit.peaks[0].area_err / self.step) if ok else (nan, nan)
        f = self.xeray[k]
        xi, xe = (f.area, f.area_err) if f is not None and f.ok else (nan, nan)
        vals = [fi, fe, xi, xe]
        if self.pileup is not None:          # pileup.correct_rows: each intensity times the spectrum's sum factor
            fac = float(self.pileup.sum_factor[k])
            vals = [float(v) * fac for v in vals]
        return tuple(float(v) for v in vals)

    def sum_point(self, k, fit):
        """The LivePoint of the sum alone at k ('two-models', or no elements given)."""
        return LivePoint(k, 'sum', fit=fit, sum=self.sum_values(k, fit))

    def engine_point(self, k, pf, stage):
        """The LivePoint of the engine's point k (``elements.PointFit`` ``pf``): its elements and Combined, and with
        ``stage`` 'sum' (the engine fitted the sum too: 'per-element', 'fit-lines') the sum's row."""
        from . import mcaelements_fit
        from . import pileup as pileup_mod
        nan = float('nan')
        results, words = {}, {}
        for arr in (self._I, self._dI, self._st, self._aerr):      # a re-sent k never keeps an old value
            arr[:, k] = np.nan
        for i, e in enumerate(self.elements):
            r = pf.each[i] if i < len(pf.each) else None
            results[e] = r
            words[e] = mcaelements_fit.words_at(pf.flags[i] if i < len(pf.flags) else None, r)
            if r is None or not r.peaks:
                continue
            pk = r.peaks[0]
            s = self.steps[e][k]
            self._I[i, k], self._dI[i, k], self._st[i, k], self._aerr[i, k] = (pk.area / s, pk.area_err / s, s,
                                                                                 pk.area_err)
        c = pf.combined if pf.combined is not None else {}
        self._cI[k], self._cdI[k], cost = mcaelements_fit.combined_at(self._I[:, k], self._dI[:, k], self._st[:, k],
                                                                       self._aerr[:, k], c)
        t = pf.total
        tI, tdI = ((t.peaks[0].area / self.step, t.peaks[0].area_err / self.step)
                   if t is not None and getattr(t, 'peaks', None) else (nan, nan))
        each = {e: (float(self._I[i, k]), float(self._dI[i, k])) for i, e in enumerate(self.elements)}
        comb = (float(self._cI[k]), float(self._cdI[k]))
        if self.pileup is not None:
            part = mcaelements_fit.ElementsFit(
                '', None, {e: dict(I=self._I[i], dI=self._dI[i]) for i, e in enumerate(self.elements)},
                dict(I=self._cI, dI=self._cdI), {e: {} for e in self.elements})
            fixed = pileup_mod.correct_elements_fit(part, self.pileup)
            each = {e: (float(fixed.each[e]['I'][k]), float(fixed.each[e]['dI'][k])) for e in self.elements}
            comb = (float(fixed.combined['I'][k]), float(fixed.combined['dI'][k]))
            fac = float(self.pileup.sum_factor[k])
            tI, tdI = float(tI) * fac, float(tdI) * fac
        return LivePoint(k, stage, fit=t if stage == 'sum' else None,
                         sum=self.sum_values(k, t) if stage == 'sum' else None, each=each, combined=comb,
                         results=results, words=words, free_sum=t, total=(float(tI), float(tdI)), cost=float(cost))


@dataclasses.dataclass
class Outcome:
    """What a Fit lines run gives (``outcome``)."""
    rows: list = dataclasses.field(default_factory=list)     # [frame, qz, energy, I, dI, I_xeray, dI_xeray]
    lines_fit: dict = None        # the recipe's settings (the window's mcaLinesFit)
    limits: object = None         # (limits, step) when there is one per row (#366), else None
    width_err: object = None      # ([error from the sum's width per row], step) (#420), else None
    fallback: str = ''            # #407
    sum_dips: object = None       # where the sum's model goes below zero (fluorescence.sum_dips; #762's follow-up)
    command: str = ''
    tooltip: str = ''             # the recommender's choice and why ('' for the reader's fit)
    notices: list = dataclasses.field(default_factory=list)  # (text, level) after the fit
    empty: str = ''               # no fit at all: what to say ('' when there are fits)
    ref: object = None
    each: list = None
    j: object = None
    step: float = None
    xeray: list = None
    options_used: object = None
    pileup: object = None         # the pile-up correction applied to the rows (lss_core.pileup.Correction, #421), or None


def pileup_mode(line_opts):
    """The Fit options' pile-up switch (#421): 'auto' (the default, ``lss_core.pileup.PILEUP_DEFAULT``: on for the
    seven-element Xspress3X's files), True or False, from ``line_opts`` ('pileup'; missing or None: the default; any
    other value: True if truthy, else False)."""
    from . import pileup
    v = (line_opts or {}).get('pileup', pileup.PILEUP_DEFAULT)
    if v is None or v == 'auto':
        return 'auto'
    return bool(v)


def pileup_wanted(line_opts, ents):
    """Whether Fit lines corrects these spectra for pile-up (#421), which the Fit options' check box shows: the
    switch as the user set it (True, False), or for 'auto' (the default) True where the spectra are from the
    detector tau was measured on (``lss_core.pileup.measured_detector``: the seven-element Xspress3X) or a tau is
    typed ('pileup_tau_us'). ``ents``: per spectrum its (ElementSpectra, point), None where it has none."""
    from . import pileup
    mode = pileup_mode(line_opts)
    if mode != 'auto':
        return mode
    ents = [e for e in (ents or []) if e is not None]
    if not ents:
        return False
    return (line_opts or {}).get('pileup_tau_us') is not None or pileup.measured_detector(ents)


def pileup_for(ents, line_opts, elements=None, times_s=None):
    """(the pile-up correction for Fit lines, or None; what to say, or '') from the Fit options' pile-up settings
    (#421; ``line_opts``: line_options(...), whose 'pileup' is the switch, ``pileup_mode``: 'auto' by default, on
    for the seven-element Xspress3X's files and off for any other detector's without a word; True on, False off;
    and 'pileup_tau_us' / 'pileup_sigma_tau_us' set tau and its error, None: the detector's measured tau) and the
    spectra's per-element data ``ents`` (per spectrum its (ElementSpectra, point), None where a spectrum has none:
    the window's mcaElementSpectra). ``elements``: the elements summed (None: all). With the switch True, None with
    a notice where there is no rate to correct with, or no tau for this detector (lss_core.pileup.NO_TAU); with
    'auto' those are left uncorrected silently (``pileup_wanted`` False). ``times_s``: per spectrum when its point
    began counting (s, NaN where unknown), kept with the correction for the per-scan check's drift term (#728)."""
    from . import pileup
    lo = line_opts or {}
    mode = pileup_mode(lo)
    if mode is False or (mode == 'auto' and not pileup_wanted(lo, ents)):
        return None, ''
    ents = list(ents or [])
    if not ents or all(e is None for e in ents):
        return None, 'Fit lines: ' + pileup.NO_RATES % (len(ents), len(ents))
    tau = lo.get('pileup_tau_us')
    sig = lo.get('pileup_sigma_tau_us')
    corr = pileup.correction_for_points(ents, elements, None if tau is None else float(tau) * 1e-6,
                                        None if sig is None else float(sig) * 1e-6, times_s=times_s)
    if corr is None:
        return None, 'Fit lines: ' + pileup.NO_TAU
    return corr, ''


def pileup_argument(line_opts):
    """What ``FluorescenceResult.pileup_correction`` / ``apply_pileup`` are given for the Fit options' pile-up
    settings (#421), the Experiment layout's way to ``pileup_for``: None (off), 'auto', True, or dict(tau_us=...,
    sigma_tau_us=...) where a tau is typed (as ``pileup_wanted``, a typed tau corrects any detector)."""
    lo = line_opts or {}
    mode = pileup_mode(lo)
    if mode is False:
        return None
    tau = lo.get('pileup_tau_us')
    if tau is not None:
        return dict(tau_us=float(tau), sigma_tau_us=lo.get('pileup_sigma_tau_us'))
    return mode


def pileup_for_result(flu, line_opts):
    """(the pile-up correction for Fit lines, or None; what to say, or ''; the argument it was made with) for the
    Experiment layout (#421): ``flu``, a FluorescenceResult made by Experiment.fluorescence (its per-element rates),
    and the Fit options' settings ``line_opts``, as ``pileup_for`` makes it from the window's spectra: under 'auto'
    the seven-element Xspress3X's files are corrected and any other detector's left as they are without a word;
    True or a typed tau where it cannot be made says why."""
    arg = pileup_argument(line_opts)
    if arg is None:
        return None, '', None
    try:
        corr = flu.pileup_correction(arg)
    except ValueError as e:
        return None, ('' if arg == 'auto' else 'Fit lines: %s' % e), None
    return corr, '', (arg if corr is not None else None)


def _pileup_scaled(values, factors, keys=None):
    """``values`` (one per row: a number, or a dict whose ``keys`` are numbers) times the row's factor."""
    if keys is None:
        return [float(v) * float(f) for v, f in zip(values, factors)]
    return [dict(v, **{k: float(v[k]) * float(f) for k in keys if k in v}) for v, f in zip(values, factors)]


def outcome(plan, both, frames, pars, scans):
    """What Fit lines gives after the fit ``both`` (fit_line_series' dict) of ``plan``: an Outcome with the rows
    [frame, qz, energy, I, dI, I_xeray, dI_xeray] (the reader's fit first, NaN where a fit failed; frame is
    ``frames``' index + 1, qz and energy read from each spectrum's header parameters ``pars``), the recipe's
    settings, the limits (#366), the width's error (#420), the fallback (#407), the command (``scans``: the scans
    the spectra came from), the list's tooltip and the notices; ``empty`` says why, where no spectrum has a fit."""
    out = Outcome()
    typed = 'Experiment type: %s (%s).\n' % (plan.kind.replace('_', ' '), plan.kind_why) if plan.recommended else ''
    # what ran, for the recipe: the recommender's choice and its error scale, or the reader's fit as planned
    fit = dict(both['fit'], error_scale=float(both.get('error_scale', 1.0))) if plan.recommended else dict(plan.fit)
    if 'method' in both:            # the choice and why, then what the list always says
        out.tooltip = typed + fluorescence.recommended_words(both)
    ref, each, j, step, xr = both['ref'], both['each'], both['j'], both['step'], both['xeray']
    out.ref, out.each, out.j, out.step, out.xeray, out.options_used = ref, each, j, step, xr, both['options']
    if not each and not any(f.ok for f in xr):
        out.empty = 'Fit lines: %s' % (ref.message or 'no line found')
        return out
    nan = float('nan')
    for i, (n, f) in enumerate(zip(frames, xr)):
        r = each[i] if each else None
        fi, fe = (r.peaks[j].area / step, r.peaks[j].area_err / step) if r is not None and j is not None else (nan, nan)
        xi, xe = (f.area, f.area_err) if f.ok else (nan, nan)
        frame = n + 1
        qz = pars[i]['Q'][2]
        energy = pars[i].get('Energy', 10.0) if isinstance(pars[i], dict) else 10.0
        out.rows.append([frame, qz, energy, fi, fe, xi, xe])     # the reader's fit first (F110 revised)
    lopt = plan.line_opts
    beamKeV, beamFrom = plan.beam_kev, plan.beam_from
    dwu = fit['detector_width']        # None: auto (#344), kept as None so the recipe says auto
    out.lines_fit = dict(options=plan.options, poisson=fit['poisson'],
                         detector_width=None if dwu is None else bool(dwu),
                         noise_kev=float(lopt['noise_kev']), strip_escapes=ESCAPES[escape_key(fit['strip_escapes'])],
                         credible=bool(fit.get('credible', True)), error_scale=float(fit.get('error_scale', 1.0)),
                         escape_used=bool((both.get('escape') or {}).get('used')),
                         noise_set=bool(plan.noise_set),
                         beam_kev=None if beamKeV is None else float(beamKeV),     # #459: the remake measures too
                         noise_used=float((both.get('noise') or {}).get('kev', lopt['noise_kev'])))
    # the preset's fit keywords (#738 A1b), as fitted: the recommender's fit chose its own (Plan.kwargs)
    for key, default in PRESET_FIT_DEFAULTS.items():
        out.lines_fit[key] = default if plan.recommended and key in NOT_RECOMMENDED else fit.get(key, default)
    if fit.get('target'):   # #738 A2: a pinned Target, named only then (an unpinned recipe's settings stay as before)
        out.lines_fit['target'] = fit['target']
    if plan.width_law and plan.law_acts() and not plan.recommended:     # #739 width law C, its switch on where the
        out.lines_fit['width_law'] = True       # law can move the fit: the remake takes the Sum's rates and holds the
        #                                         law too (named only then: a recipe without it, saved before the law
        #                                         or with the switch off, is remade with every width as before it)
    esc = float(both.get('escape_scale', 1.0))
    if esc != 1.0:          # #548: the scan's own escape scale, so that a remake strips as this fit did
        out.lines_fit['escape_scale'] = esc
    if plan.preset:         # #636: the preset in full, for the recipe's comment and the files' header
        out.lines_fit['preset'] = copy.deepcopy(plan.preset)
        if not (plan.law_acts() and not plan.recommended):     # #739: the law's switch recorded only where it can
            width = out.lines_fit['preset'].get('width')       # move the fit, as the recipe's width_law (main man,
            if isinstance(width, dict):                        # 2026-12-21): elsewhere the text is as before it
                width.pop('rate_law', None)
    if engine_route(plan.preset, combined=True):        # #809 item 2: what a recipe through the one entry needs
        fe = both.get('elements')
        if fe is not None and len(getattr(fe, 'each', None) or ()) > 0:
            out.lines_fit['elements'] = True            # the engine fitted the elements: the recipe makes them
        if plan.recommended:
            out.lines_fit['recommended'] = True         # the method chosen from the conditions: not remade there
    # #366: where Fit lines gives no number, each spectrum's 95 % interval (fit_line_series' limits), kept
    # with the rows it belongs to: a merge or a remake makes new rows, and the limits no longer apply
    lims = both.get('limits') or []
    out.limits = (lims, float(step)) if len(lims) == len(out.rows) else None
    # #420 (owner, 2026-12-04: "Keep the error terms separate as this is more controlled"): the error from the
    # uncertainty of the sum's width, per spectrum, its own column beside dI; kept with these rows as the limits
    werr = both.get('width_err')
    out.width_err = (([float(v) for v in werr], float(step))
                     if werr is not None and len(werr) == len(out.rows) else None)
    out.fallback = both.get('fallback') or ''       # #407: flagged on its rows, in the header
    out.sum_dips = both.get('sum_dips')             # #762's follow-up: said in the header, the Messages pane and
    #                                                 the Fit check (the fallback's words say it too)
    pu = plan.pileup
    if pu is not None:      # #421: every intensity times its spectrum's pile-up factor, after the fit (lss_core.pileup)
        from . import pileup as pileup_mod
        out.rows = pileup_mod.correct_rows(out.rows, pu)
        if out.limits:
            out.limits = (_pileup_scaled(out.limits[0], pu.sum_factor, ('upper', 'area', 'error', 'lower')),
                          out.limits[1])
        if out.width_err:
            out.width_err = (_pileup_scaled(out.width_err[0], pu.sum_factor), out.width_err[1])
        out.pileup = pu
        out.lines_fit['pileup'] = pu.settings()
    o_used = both['options']
    bad = sum(not f.ok for f in xr)
    # the first failure's reason in the notice: #694, where every XeRay fit failed in CI and the log could not say why
    why_bad = next((f.message for f in xr if not f.ok), '')
    line = 'line at %.4g' % ref.peaks[j].centre if each and j is not None else 'line'
    # what ran: the reader's fit (default), or, chosen from the conditions, the method that ran in plain words
    ran = None if both.get('method', 'default') == 'default' else (both.get('label') or both['method'])
    what = ("the reader's fit (default)" if 'method' not in both else
            "the reader's fit as set" if ran is None else ran)
    anchored = (both.get('held_width_law') or {}).get('source') == 'series'     # #739: the law at the series' width
    out.command = 'Flu Fit lines, scans=[%s], %s of the %s%s, %s on %s background%s, and XeRay beside it' % (
        ', '.join(str(int(v)) for v in sorted(scans)), what, line,
        ' (FWHM %.3g)' % ref.peaks[j].fwhm if each and j is not None else '', o_used.shape, o_used.background,
        ''.join(t for t, on in ((', Poisson weights', fit['poisson']),         # what ran (the recipe's)
                                (', data weights (legacy)', not fit['poisson']),
                                (', width from the detector at %.4g keV' % (both['width_at'] or 0),
                                 both['width_at'] is not None and not anchored),
                                # #739 width law C: Width 'detector' on a series holds the series' own width
                                (", width the series' own at %.4g keV, held by the law in the rate"
                                 % (both['width_at'] or 0), both['width_at'] is not None and anchored),
                                (', width from the sum', both['width_at'] is None and not o_used.fwhm),
                                (noise_words(both), True),       # #459: which detector noise, and whence
                                (law_words(plan.law), True),     # #739: the rates for the width's law
                                (LAW_OFF_WORDS, not plan.width_law and plan.law_acts() and not plan.recommended),
                                (', Si escapes stripped', escape_key(fit['strip_escapes']) == 'strip'),
                                (', escape x%.2f (the scan\'s own, fitted below the edge)' % esc, esc != 1.0),
                                (', Si escape: auto, %s' % ('fitted' if out.lines_fit['escape_used'] else 'stripped'),
                                 escape_key(fit['strip_escapes']) == 'auto'),
                                (', Si escape fitted', escape_key(fit['strip_escapes']) == 'fit'),
                                (', no check of the sum\'s line', not fit.get('credible', True)),
                                (', errors times %.4g' % fit.get('error_scale', 1.0),
                                 fit.get('error_scale', 1.0) != 1.0)) if on))
    if 'method' in both:
        out.command += ', ' + fluorescence.recommended_command(both)
    if both.get('fallback'):                    # #407: _flu.txt's header (and the workbook's) says so
        out.command += ', fallback: ' + both['fallback']
    dip_words = fluorescence.dip_words(out.sum_dips, bool((both.get('escape') or {}).get('used'))) \
        if out.sum_dips else ''
    if dip_words and dip_words not in out.command:     # a line that passed: the header says it (#762's follow-up)
        out.command += ', ' + dip_words
    if plan.preset:         # #636: every fit names its preset, what differs from its built-in, and what waits
        out.command += ', ' + mcapresets.summary(plan.preset)
        edited = mcapresets.edits(plan.preset)
        if edited:
            out.command += ' (per element: %s)' % '; '.join(edited)
        left_out = mcapresets.to_legacy(plan.preset)[3]
        if left_out:
            out.command += ' (left out: %s)' % '; '.join(left_out)
    if pu is not None:      # #421: _flu.txt's header says the numbers are corrected, by how much
        out.command += pu.words()
        out.notices.append((pu.notice(), 'info'))
    noise = both.get('noise') or {}
    meas = noise.get('measured')
    if noise.get('source') == 'run':              # #459: the detector's width measured from the run
        out.notices.append((
            'Fit lines: the detector\'s noise measured from the elastic peak at %.4g keV on the series\' '
            'sum (beam %.4g keV, %s): %.3g ± %.2g keV FWHM, used in place of the assumed %.2g keV. Set the '
            'Detector noise in the Fit options to use your own.'
            % (meas['centre'], beamKeV, beamFrom, noise['kev'], meas['noise_err'] or 0.0,
               fluorescence.NOISE_KEV_DEFAULT), 'info'))
    elif meas is not None:
        energies = [p.get('Energy') if isinstance(p, dict) else None for p in pars]
        out.notices.append((
            'Fit lines: the detector\'s width was not measured from the run (%s); the fit used %.3g keV.'
            % (run_width_why(meas, beamKeV, energies), noise.get('kev', fluorescence.NOISE_KEV_DEFAULT)), 'info'))
    esc_fit = both.get('escape')
    if esc_fit and esc_fit.get('why'):          # #366: what 'auto' or 'fit' did with the escape, and why
        out.notices.append(('Fit lines, Si escape (%s): %s' % (both.get('escape_mode', ''), esc_fit['why']), 'info'))
    if dip_words:                               # #762's follow-up: never an unreported negative model
        out.notices.append(('Fit lines: %s%s.' % (dip_words[0].upper(), dip_words[1:]), 'warning'))
    if out.limits and both.get('fallback'):     # #407: never refuse
        n_lim = sum(1 for v in out.limits[0] if v['limit'])
        out.notices.append((
            'Fit lines, %s (signed areas, flagged; the rows\' tooltips say why). Export writes their 95 %% '
            'intervals to _flu_limits.txt, %d of them upper limits.' % (fallback_words(both['fallback']), n_lim),
            'info'))
    elif out.limits:        # not reached since #739 step 9b (only missing input gives no number, and it has no
        # limits); kept so that a result with limits and no number still says so
        n_lim = sum(1 for v in out.limits[0] if v['limit'])
        out.notices.append((
            'Fit lines gave no number (%s): the list shows each spectrum\'s 95 %% interval instead, '
            '%d of them upper limits; Export writes them to _flu_limits.txt.'
            % (both.get('refused') or 'no line in the sum', n_lim), 'info'))
    out.notices.append((
        'Fit lines, %d spectra: %s%s; XeRay beside '
        'it%s. XeRay\'s error is sqrt(counts in the window), too small where the background is large.'
        % (len(frames), "the reader's fit (the default; plotted, merged and exported)" if 'method' not in both
           else "the reader's fit as set (the fit chosen from the conditions ran none of the table's "
           "methods; plotted, merged and exported)" if ran is None else
           '%s (chosen from the conditions; plotted, merged and exported)' % ran,
           ' (sum: %s)' % ref.summary() if each else ' failed (%s)' % (ref.message or 'no line'),
           ', %d of its fits failed (the first: %s)' % (bad, why_bad) if bad else ''), 'info'))
    return out


def fallback_words(fallback):
    """The Messages pane's words for Fit lines' ``fallback`` (the engine's words, #739 step 9b): what was done
    where the sum's line was not used. The fallback off gives the unchecked fit, at the sum's line as found
    (``elements.UNCHECKED``); a line asked for outside the box (``fluorescence.OUTSIDE_BOX``) is read at the
    asked energy from what the box holds; else the line is absent or not credible, and each spectrum is fitted
    at the detector's width."""
    from .fitcore import elements, fluorescence
    if fallback.startswith(elements.UNCHECKED):
        return ('the sum\'s line failed its check and the Fallback is off, so each spectrum\'s number is the '
                'unchecked fit, at the sum\'s line as found')
    if fallback.startswith(fluorescence.OUTSIDE_BOX.split('(')[0]):
        return ('fallback: the line asked for is outside the box, so each spectrum was fitted at the detector\'s '
                'width at the asked energy, from what the box holds of the line')
    return ('fallback: the sum\'s line is %s, so each spectrum was fitted at the detector\'s width'
            % ('absent' if fallback.startswith('no line in the sum') else 'not credible'))


def preset_keywords(preset, line_options=None, family=None):
    """``FluorescenceResult.fit_lines``' keywords that ``preset`` sets (#738 A1b; ``fitcore.presets.to_options``: the
    sum's four and its ``extra``), as a recipe carries them: ``options`` (``line_options`` with the preset's sum
    section and pins), ``poisson``, ``detector_width``, ``noise_kev``, ``strip_escapes`` (the window's form, True for
    'strip'), ``family``, ``fallback``, ``limits_when_refused``, ``width_from_run``, and ``target`` where Target is
    pinned (#738 A2). ``family``: the line's family for the family's lines at the window's edge (None: as
    ``to_options`` guesses it)."""
    from .fitcore import presets as fit_presets
    po = fit_presets.to_options(preset, line_options=line_options, family=family)
    kw = dict(options=po.sum['options'], poisson=po.extra['poisson'], detector_width=po.sum['detector_width'],
              noise_kev=float(po.sum['noise_kev']), strip_escapes=ESCAPES[escape_key(po.sum['strip_escapes'])])
    kw.update({k: po.extra[k] for k in PRESET_FIT_DEFAULTS})
    if po.extra.get('target'):
        kw['target'] = po.extra['target']
    return kw


def engine_route(preset, combined=False):
    """True where a recipe remakes Fit lines' rows through the one entry (#809 item 2; ``FluorescenceResult.fit_lines``'
    ``preset``): the preset's Model 'per-element' or 'fit-lines', or its Main result 'combined' where the rows may be
    Combined (``combined``). False without a preset, and under 'two-models' with the sum's rows (every built-in):
    Fit lines' own fit, whose recipe is as before."""
    if not preset:
        return False
    f = mcapresets.validate(preset)[0]['fit']
    return f['model'] != 'two-models' or (bool(combined) and f['main'] == 'combined')


def recipe_elements(lines_fit, combined=False):
    """True where a recipe's ``exp.fluorescence(...)`` makes the elements (``elements=True``, #809 item 2): its rows
    go through the one entry (``engine_route``) and the elements were fitted there (``lines_fit['elements']``, which
    ``outcome`` sets, or ``combined``: the rows are Combined, the elements' fits added)."""
    lf = lines_fit or {}
    return engine_route(lf.get('preset'), combined) and (bool(combined) or bool(lf.get('elements')))


PRESET_INDENT = '    preset='


def preset_literal(preset):
    """The validated ``preset`` as the Python literal a recipe's ``flu.fit_lines(..., preset=...)`` carries (#809
    item 2): its keys sorted and its lines wrapped (pprint), each continuation under the first, every float by its
    repr, so that the recipe run or parsed (``live.parse``) gives back the same validated dict."""
    import pprint
    text = pprint.pformat(mcapresets.validate(preset)[0], width=120 - len(PRESET_INDENT), sort_dicts=True)
    return text.replace('\n', '\n' + ' ' * len(PRESET_INDENT))


def recipe_line(lines_fit, pymca=None, combined=False):
    """The recipe's ``flu.fit_lines(...)`` line for Fit lines' settings ``lines_fit`` (Outcome.lines_fit, the
    window's mcaLinesFit): the same fit, remade live (#145). ``pymca``: (group, mode) of PyMca's fit beside, or
    None. ``combined``: the rows are Combined, the elements' fits added (the window's, where Combined is the main
    result). Where the rows go through the one entry (``engine_route``, #809 item 2) the preset is the call's last
    keyword, ``preset=`` (``preset_literal``), after ``sum_rows=True`` where Combined is asked and the rows are the
    sum's; elsewhere it is the '# preset: <json>' comment line before the call, as since #636."""
    lf = lines_fit
    # the fit chosen from the conditions: its check of the line and its error scale, where not the default
    noise_guess = abs(float(lf['noise_kev']) - fluorescence.NOISE_KEV_DEFAULT) > 1e-12
    chosen = ''.join(t for t, on in ((', credible=False', not lf.get('credible', True)),
                                     (', noise_set=%r' % bool(lf.get('noise_set')),     # the fallback's words
                                      'noise_set' in lf and bool(lf['noise_set']) != noise_guess),
                                     (', error_scale=%r' % float(lf.get('error_scale', 1.0)),
                                      float(lf.get('error_scale', 1.0)) != 1.0),
                                     (', beam_kev=%r' % lf.get('beam_kev'),     # #459: the remake measures the
                                      lf.get('beam_kev') is not None),          # detector's width as the window did
                                     (', pileup=%r' % (lf.get('pileup'),),      # #421: the same correction
                                      bool(lf.get('pileup'))),
                                     (', width_law=True', bool(lf.get('width_law'))),   # #739: the Sum's rates
                                     (', escape_scale=%r' % float(lf.get('escape_scale', 1.0)),    # #548: the
                                      float(lf.get('escape_scale', 1.0)) != 1.0)) if on)          # scan's own
    chosen += ''.join(', %s=%r' % (k, lf.get(k, d)) for k, d in PRESET_FIT_DEFAULTS.items()     # #738 A1b: the
                      if lf.get(k, d) != d)                                                       # preset's
    chosen += ', target=%r' % lf['target'] if lf.get('target') else ''        # #738 A2: a pinned Target
    route = engine_route(lf.get('preset'), combined)
    note = '# preset: %s\n' % mcapresets.to_json(lf['preset']) if lf.get('preset') and not route else ''    # ast
    last = ''                                                                           # drops it (live.parse)
    if route:               # #809 item 2: the one entry remakes these rows, from the preset
        p = mcapresets.validate(lf['preset'])[0]
        last = ', sum_rows=True' if p['fit']['main'] == 'combined' and not combined else ''
        last += ',\n%s%s' % (PRESET_INDENT, preset_literal(p))
    return note + 'flu.fit_lines(peaks.%r, poisson=%r, detector_width=%r, noise_kev=%r, strip_escapes=%r%s%s%s)\n' % (
        lf['options'], lf['poisson'], lf['detector_width'], lf['noise_kev'], lf['strip_escapes'], chosen,
        ', pymca=True, pymca_group=%r%s' % (pymca[0], ", pymca_mode='each'" if pymca[1] == 'each' else '')
        if pymca is not None else '', last)


# Experiment.fluorescence's keywords a recipe carries
RECIPE_KEYS = ('window', 'monitor', 'calibration', 'channels', 'absfac', 'monitor_gain', 'per_photon')


def fluorescence_keywords(window, monitor='Monc', calibration=None, errors=None, absfac=None, gain=None,
                          channels=None, every=False, monitor_doubt=None, elements=False, divide_by=None):
    """The keywords of a recipe's ``exp.fluorescence(...)``, in the order the window's fluorescenceScript wrote them
    (moved out of it, #399). ``window``: (lo, hi) keV; ``monitor``: a column or None (no monitor); ``calibration``:
    the typed (con, lin, qua), or None (each spectrum's own); ``errors``: an ErrorModel or what errors.as_model takes
    (written always: a script without it is legacy); ``absfac``: the absorber model, or None where none is to be
    written (the window: no absorber in, or no monitor); ``gain``: 'photons' (per_photon=True), True
    (monitor_gain=True), or False/None (monitor_gain=False written where the monitor is Monc, the script default
    being True since #333); ``channels``: the elements summed, or None. ``every``: also the keywords at their
    defaults (monitor=, absfac=None, monitor_gain=False), as the experiment layout writes them. ``monitor_doubt``:
    the monitor rule's settings the points were judged with (#621, lss_core.preferences.monitor_doubt: every key),
    written last; None writes nothing: not applied, as every recipe before #621. ``elements``: ``elements=True``
    written after it, where the recipe's Fit lines fits the elements through the one entry (``recipe_elements``,
    #809 item 2); False writes nothing, as before. ``divide_by`` (#921): written last, only when it is not Monc."""
    from .errors import as_model, script_kw
    from . import divisor
    kw = ['window=(%r, %r)' % (window[0], window[1])]
    if every or monitor != 'Monc':
        kw.append('monitor=%r' % (monitor,))
    if calibration is not None:
        kw.append('calibration=(%r, %r, %r)' % tuple(float(c) for c in calibration))
    kw.append(script_kw(as_model(errors)))
    if absfac is not None or every:
        kw.append('absfac=%r' % (absfac,))      # always where an absorber is in: the script default follows the
    if gain:                                    # energy (2026-11-29)
        kw.append('per_photon=True' if gain == 'photons' else 'monitor_gain=True')
    elif every or monitor == 'Monc':
        kw.append('monitor_gain=False')         # scripts apply the gain by default since 2026-12-01 (#333)
    if channels:
        kw.append('channels=%r' % (channels,))
    if monitor_doubt is not None:
        kw.append('monitor_doubt=%r' % (monitor_doubt,))
    if elements:
        kw.append('elements=True')              # #809 item 2: the one entry fits them
    if divisor.script_kw(divide_by):            # #921: what the spectra were divided by, when not Monc
        kw.append(divisor.script_kw(divide_by))
    return kw


def fluorescence_recipe(scans, kwargs, lines_fit=None, combined=False):
    """A recipe (lss_core.live) for ``Experiment.fluorescence(scans, **kwargs)`` and, with ``lines_fit``, the Fit
    lines that followed. Every keyword is written (``fluorescence_keywords(..., every=True)``), errors= and absfac=
    too (None: the core's default; a recipe without them would be remade with the defaults of before 2026-11-28 and
    11-29, live.remake). No window given: Experiment.fluorescence's own default, read from its signature.
    ``combined``: the rows are Combined (``recipe_line``); with the elements fitted through the one entry the call
    makes them (``elements=True``, ``recipe_elements``; #809 item 2)."""
    import inspect
    from . import absorbers
    from .experiment import Experiment
    window = kwargs.get('window')
    if window is None:
        window = inspect.signature(Experiment.fluorescence).parameters['window'].default
    gain = 'photons' if kwargs.get('per_photon') else bool(kwargs.get('monitor_gain', True))
    kw = fluorescence_keywords(tuple(float(v) for v in window), monitor=kwargs.get('monitor', 'Monc'),
                               calibration=kwargs.get('calibration'), errors=kwargs.get('errors'),
                               absfac=kwargs.get('absfac'), gain=gain,
                               channels=list(kwargs['channels']) if kwargs.get('channels') else None, every=True,
                               monitor_doubt=kwargs.get('monitor_doubt'),
                               elements=recipe_elements(lines_fit, combined), divide_by=kwargs.get('divide_by'))
    if kwargs.get('pre') is not None:           # #933, #936: the object, where the keywords above cannot say it all
        kw.append('pre=%r' % (kwargs['pre'],))
    head = 'from lss_core import absorbers\n' if isinstance(kwargs.get('absfac'), absorbers.Foils) else ''
    head += 'from lss_core.fitcore import peaks\n' if lines_fit else ''
    text = '%sflu = exp.fluorescence(%r, %s)\n' % (head, sorted(int(n) for n in scans), ', '.join(kw))
    return text + (recipe_line(lines_fit, combined=combined) if lines_fit else '')


NO_ELEMENT_SPECTRA = 'Fit lines: no element has spectra to fit as a series; the sum is fitted alone.'
ELEMENT_AXES = ("Fit lines: element %d's spectra have different energy axes (its calibration changes between "
                "points); it is left out of the per-element fits.")


def elements_series(ents, elements, pars, norm, typed=None):
    """The per-element fits' series (#570; moved out of the window's mcaElementsSeries, #399): ({element: [its
    series (energy keV, y, sigma) per spectrum, None where the element is absent]}, [the elements left out because
    their spectra do not share an energy axis, to be said with ELEMENT_AXES]). ``ents``: (mcaelements.ElementSpectra,
    row) per spectrum; ``pars``: each spectrum's header parameters; ``norm(i)``: (monitor counts, absorber factor,
    gain factor, ErrorModel) of spectrum ``i``, or None with no monitor (called only where an element is present);
    ``typed``: the typed calibration (con, lin, qua), or None: each element's own #@CALIB, else the spectrum's."""
    spectra, dropped = {}, []
    for e in elements:
        lst = []
        for i, ((es, p), par) in enumerate(zip(ents, pars)):
            k = es.elements.index(e) if e in es.elements else None
            if k is None or not es.present[p, k]:
                lst.append(None)
                continue
            cal = typed
            if cal is None:
                cal = tuple(es.calib[p, k])
                if not np.all(np.isfinite(cal)):
                    cal = tuple(par['Calib'])
            nm = norm(i)
            if nm is None:
                lst.append(fluorescence.normalise_spectrum(es.counts[p, k], par, None, cal))
            else:
                mon, a, g, model = nm
                lst.append(fluorescence.normalise_spectrum(es.counts[p, k], par, mon, cal, model, a, g))
        used = [s for s in lst if s is not None]
        if not used:
            continue
        if any(len(s) != len(used[0]) or not np.allclose(s[:, 0], used[0][:, 0]) for s in used):
            dropped.append(e)
            continue
        spectra[e] = lst
    return spectra, dropped


def elements_dt_factors(ents, elements):
    """{element: [the Xspress3's dead-time factor f per spectrum, NaN where the element is absent]} for the elements'
    own fits (ElementSpectra.dt_factor, 1.0 where the file has no #@DCT); the fit code weights the elements by them (the
    counts are already times f). ``ents``: (ElementSpectra, point) per spectrum. NaN goes in as 1.0, with no weight
    (mcaelements_fit.dt_factors_of)."""
    out = {}
    for e in elements:
        row = []
        for es, p in ents:
            i = es.elements.index(e) if e in es.elements else None
            row.append(float(es.dt_factor[p, i]) if i is not None and es.present[p, i] else float('nan'))
        out[e] = row
    return out


def _element_parts(es, p):
    """scatter_seen's parts of point ``p`` of ElementSpectra ``es``: each present element's counts and calibration.
    The files' first channel is not kept there, so 1 is taken: one channel (at most 0.02 keV) moves no window much."""
    return [(es.counts[p, i], tuple(es.calib[p, i]), 1) for i in range(len(es.elements)) if es.present[p, i]]


def elements_beams(ents, wavelengths=None):
    """Each spectrum's beam energy (keV; NaN where not known), for the per-element fits' scatter held (#632):
    ElementSpectra.energy at its point (the files' ``#Energy``). ``ents``: (ElementSpectra, point) per spectrum. With
    ``wavelengths`` (its scan's ``#W`` in Å, or None, per spectrum) each is beam_of's (#658): the file's #Energy unless
    it is stale and the scatter peak sits at the wavelength's energy (the elements' counts looked at), the wavelength's
    where the file gives none; ``moving`` is the file's #Energy over all its points."""
    out = []
    for k, (es, p) in enumerate(ents):
        e = getattr(es, 'energy', None)
        v = float(e[p]) if e is not None and p < len(e) else float('nan')
        if wavelengths is None:
            out.append(v if v > 0 else float('nan'))
            continue
        kev, _how = beam_of(v, wavelengths[k], lambda es=es, p=p: _element_parts(es, p),
                            energy_moves(e) if e is not None else False)
        out.append(kev if kev is not None else float('nan'))
    return out


def pars_beams(pars, wavelengths=None, data=None, scans=None):
    """Each spectrum's beam energy (keV; NaN where not known) from its header parameters ``pars`` (each a dict with
    the file's ``#Energy`` as 'Energy'), by elements_beams' rule: the experiment layout's (#642), which reads the
    elements through Experiment.fluorescence, not ElementSpectra, so that its per-element fits hold the scatter as the
    window's do. With ``wavelengths`` (Å or None per spectrum), ``data`` (the parser's Data per spectrum, its summed
    counts) and ``scans`` (the scan of each spectrum, so that an energy scan's moving #Energy is seen), beam_of's
    (#658), as elements_beams with wavelengths."""
    out = []
    moves = {}
    if wavelengths is not None and scans is not None:
        for s in set(scans):
            moves[s] = energy_moves([p.get('Energy') if isinstance(p, dict) else None
                                     for p, t in zip(pars, scans) if t == s])
    for k, p in enumerate(pars):
        e = p.get('Energy') if isinstance(p, dict) else None
        try:
            v = float(e)
        except (TypeError, ValueError):
            v = float('nan')
        if wavelengths is None:
            out.append(v if v > 0 else float('nan'))
            continue
        parts = None
        if data is not None and isinstance(p, dict) and isinstance(data[k], dict):
            parts = (lambda d=data[k], q=p: [spectrum_part(d, q)])
        kev, _how = beam_of(v, wavelengths[k], parts, moves.get(scans[k], False) if scans is not None else False)
        out.append(kev if kev is not None else float('nan'))
    return out


def elements_options(plan, dt, beams=None):
    """The per-element fits' options (procjob.fit_elements_job's): the sum's as set, before the recommender's
    replace them; ``dt``: elements_dt_factors(...); ``beams``: elements_beams(...), each spectrum's beam energy, which
    the line model's scatter held needs (mcaelements_fit.line_model, #632). The plan's ``elements_extra`` (the
    preset, ``{'preset': p}``, #636: mcaelements_fit.preset_options makes the per-element options from it) is merged
    last; empty, the fit is the one before presets."""
    return dict(options=plan.options, noise_kev=plan.line_opts['noise_kev'], noise_set=plan.noise_set,
                beam_kev=plan.beam_kev, dt_factors=dt, beams=beams, **plan.fit, **plan.elements_extra)


# ---- the per-element fits after the sum (#570; the owner, 2026-12-10: "do the individual fits after the sum and sum
# fit results plotting")
ELEMENTS_START = ('Fit lines: the sum is fitted and drawn; now the %d elements (Stop fitting stops them; the sum '
                  'stays).')
ELEMENTS_STOPPED = 'Fit lines: the per-element fits were stopped; the sum is as it was fitted.'   # the Experiment layout's
# the window's (#743 ruling 1, main man's reading of the owner's words, 2026-12-20): k of n fitted when Stop came, then
# 'saved' (the save after Fit lines writes the sum) or 'kept' (nothing saves it: auto-save off, no write access)
ELEMENTS_STOPPED_AT = 'Fit lines: the per-element fits were stopped at %d of %d; they are not saved, and the sum is %s.'
ELEMENTS_STOPPED_NO_COUNT = 'Fit lines: the per-element fits were stopped; they are not saved, and the sum is %s.'
ELEMENTS_DROPPED = ('Fit lines: the result rows changed while the elements were fitted (a sum, a merge or another '
                    'selection); the per-element fits are dropped. Fit lines again to make them.')
ELEMENTS_RECOMMENDED = ('Fit lines: the per-element fits are the fit code\'s method (lss_core.fitcore.elements); the sum '
                        'is the method chosen from the conditions, so the combined result and the sum differ in '
                        'method.')


def elements_recommended_notice(both):
    """``ELEMENTS_RECOMMENDED`` where the sum was chosen from the conditions and the elements were not: under
    'two-models' only; under the others the recommender runs the engine for both (the review's M2 of #739 step 9).
    '' otherwise."""
    return ELEMENTS_RECOMMENDED if (both or {}).get('model', 'two-models') == 'two-models' else ''


def elements_failed_text(exc):
    """What Fit lines says when the per-element fits raised ``exc``: they are skipped, the sum stands."""
    return 'Fit lines: the per-element fits failed (%s) and are skipped; the sum is as it was fitted.' % exc


def run_elements(spectra, data, options, both, progress=None, po=None):
    """the fit code's per-element fits of ``spectra`` ({element: [spectrum per point]}) after the sum ``data``, from the
    sum's own result ``both`` (not fitted again), in a process of its own (procjob.fit_elements_job, as the window
    runs it: the one entry's second half, #739 step 9). ``options``: elements_options(...); ``po``: the plan's
    ``engine_options()``. ``both`` gets the main result named ('main', 'main_asked', 'words': ``take_main``).
    Returns the ElementsFit (lss_core.mcaelements_fit)."""
    task = procjob.start(procjob.fit_elements_job, (spectra, data, options), dict(sum_result=both, po=po, named=True),
                         label='Fit lines', progress=progress)
    return take_main(both, task.get())


def take_main(both, rest):
    """``procjob.fit_elements_job``'s result ``rest`` (``mcaelements_fit.fit_rest``'s dict) taken into the sum's
    result ``both``: its 'main', 'main_asked' and 'words'. Returns the ElementsFit. A bare ElementsFit (a script's
    job) is returned as it is, ``both`` unchanged."""
    if not isinstance(rest, dict):
        return rest
    both.update({k: rest[k] for k in ('main', 'main_asked', 'words') if k in rest})
    return rest['elements']


def name_main(both, plan, data):
    """The main result named where no element is fitted after the sum (one element, or the per-element fits off):
    ``model.fit_rest`` with no elements (#739 step 9a), in place, at once (no fit runs). Returns ``both``."""
    from .fitcore import model
    return model.fit_rest(both, plan.engine_options(), None, data)


REMAKE_REFUSED = "scripts can't remake the method chosen from the conditions under %s yet"


def remake_refusal(lines_fit, combined=False):
    """'' where a recipe remakes Fit lines' rows as they were made, else why not (the review's B2 of #739 step 9).
    Since #809 item 2 a recipe remakes the rows of every model (the preset's ``fit.model``, ``lines_fit['preset']``)
    and Combined's (``combined``: the rows are Combined), through the one entry (``engine_route``,
    ``FluorescenceResult.fit_lines``' ``preset``); the method chosen from the conditions there
    (``lines_fit['recommended']``) is not remade so yet, and says so. Under 'two-models' with the sum's rows the
    recommender's fit is remade as before."""
    lf = lines_fit or {}
    pre = lf.get('preset')
    if not engine_route(pre, combined) or not lf.get('recommended'):
        return ''
    model = mcapresets.validate(pre)[0]['fit']['model']
    return REMAKE_REFUSED % ('Combined' if model == 'two-models' else 'the %r model' % model)


# the files' words for the result the rows hold: what was written, plainly (the review's M2 of #739 step 9; the
# preset's choice labels, presets.MAINS, also say when each applies)
MAIN_WORDS = {'sum': "the sum's fit", 'combined': "Combined (the elements' fits added)"}
# why Combined, asked, was not written (the review's S1 of #739 step 9): the elements' stage did not give it
MAIN_NOT_WRITTEN = {'stopped': 'the per-element fits were stopped', 'failed': 'the per-element fits failed',
                    'dropped': 'the per-element fits were dropped (the rows changed meanwhile)'}


def main_line(both, written=None, why=''):
    """The files' line naming the scan's main result (#736's A: "the export names which one it wrote"; #739 step 9):
    'main result: ' and its words (``MAIN_WORDS``). ``written``: the result the rows hold ('sum' or 'combined';
    None: ``both['main']``, the entry's); where Combined was asked and the sum's are written, why: ``why`` (a key of
    ``MAIN_NOT_WRITTEN``: the elements' stage stopped, failed or dropped) or the entry's word (fewer than two elements
    fitted). '' where Fit lines named nothing (no Fit lines result)."""
    both = both or {}
    main = written if written is not None else both.get('main')
    if main not in MAIN_WORDS or ('main' not in both and 'main_asked' not in both):
        return ''
    lead = 'the main result: '
    said = ''
    if main == 'sum' and both.get('main_asked') == 'combined':
        if why:
            said = 'Combined asked, but %s' % MAIN_NOT_WRITTEN.get(why, why)
        else:
            words = [w for w in (both.get('words') or []) if str(w).startswith(lead)]
            said = words[-1][len(lead):] if words else ''
    return 'main result: %s%s' % (MAIN_WORDS[main], ' (%s)' % said if said else '')


def main_rows(rows, edata):
    """Fit lines' rows [frame, qz, energy, I, dI, I_xeray, dI_xeray] with Combined's I and dI (``edata``, the
    per-element result, ``ElementsData``: its ``combined_I``, ``combined_dI``, NaN where no element has a value) in
    place of the sum's, where Combined is the scan's main result (#736's A, #739 step 9). XeRay's stay beside."""
    out = []
    for r, ci, cd in zip(rows, edata.combined_I, edata.combined_dI):
        r = list(r)
        r[3], r[4] = float(ci), float(cd)
        out.append(r)
    return out


def elements_rows(fit, frames, pars, pileup=None):
    """(the sum's fit, ElementsData or None, '' or what to say) from the per-element fit ``fit`` of the spectra
    ``frames`` (0-based) with header parameters ``pars``. The only place an ElementsFit is read: storage, exports
    and views read the ElementsData (lss_core.mcaelements_store). ``pileup``: the plan's pile-up correction (#421):
    each element's line times its own factor (lss_core.pileup.correct_elements_fit), or None."""
    from . import mcaelements_store
    total = fit.total
    if getattr(fit, 'failed', None):      # the fit code's stage failed: the sum stands, the elements are skipped
        return total, None, ('Fit lines: the fit code\'s per-element fits failed (%s) and are skipped; the sum is as it '
                             'was fitted.' % fit.failed)
    if pileup is not None:
        from . import pileup as pileup_mod
        fit = pileup_mod.correct_elements_fit(fit, pileup)
    energy = [p.get('Energy', 10.0) if isinstance(p, dict) else 10.0 for p in pars]
    data = mcaelements_store.build(fit, [n + 1 for n in frames], [p['Q'][2] for p in pars], energy)
    return total, data, ''


def elements_extra_words(extra):
    """What the per-element options say where they differ, else ''. ``extra``: ``mcapresets.to_legacy``'s extras,
    ``{'preset': p}`` (#636): the parts in which the preset differs from its built-in (``mcapresets.edits``: "tail
    free; scatter: elastic only; other lines: none", joined by '; '), '' for an unedited built-in; or a script's
    'background', 'prior_kev' and 'fwhm_bounds', named where they differ from fitcore's defaults ("background: scale,
    pulls 20/20 eV, FWHM 40-400 eV")."""
    from .fitcore import elements as fce
    extra = extra or {}
    if isinstance(extra.get('preset'), dict):
        return '; '.join(mcapresets.edits(extra['preset']))
    d = fce.ElementsOptions()
    out = []
    if 'background' in extra and extra['background'] != d.background:
        out.append('background: %s' % extra['background'])
    if 'prior_kev' in extra and tuple(extra['prior_kev']) != tuple(d.prior_kev):
        out.append('pulls %g/%g eV' % tuple(1000 * v for v in extra['prior_kev']))
    if 'fwhm_bounds' in extra and tuple(extra['fwhm_bounds']) != tuple(d.fwhm_bounds):
        out.append('FWHM %g-%g eV' % tuple(1000 * v for v in extra['fwhm_bounds']))
    return ', '.join(out)


def elements_command(command, d, extra=None):
    """The command of the per-element result ``d``: the sum's ``command``, its elements and the fit code's method, and
    the per-element options (``extra``) where they differ (``elements_extra_words``)."""
    from . import mcaelements_store
    words = elements_extra_words(extra)
    return '%s -- per-element fits of %s (method: %s%s)' % (command, mcaelements_store.elements_words(d), d.method,
                                                          '; ' + words if words else '')


def elements_item(d, scans, command, extra=None, preset=None):
    """The workbook item of the per-element result ``d`` (kind 'fluorescence elements', long form), with its recipe
    (a comment only: the sum's own recipe remakes the sum; the elements are made again by Fit lines)."""
    from . import mcaelements_store
    arr, cols = mcaelements_store.long_rows(d)
    settings = dict(method=d.method, elements=[int(e) for e in d.elements], command=str(command),
                    element_codes='the column element: 0 is the combined result, 1 to 7 the detector elements',
                    flag='0: a value, 1: none (the element is absent or no line was fitted)',
                    notes={str(e): list(v) for e, v in (d.notes or {}).items() if v},
                    sum_free=mcaelements_store.sum_free(d),        # the ratio's denominator, kept for a reopen
                    key=mcaelements_store.key_settings(d.key))     # what it is of: a reopened one is checked too
    if preset:
        settings['preset'] = copy.deepcopy(preset)      # #636: the preset in full, as the sum's recipe comment
    if elements_extra_words(extra):
        settings['elements_options'] = elements_extra_words(extra)      # named only when not fitcore's defaults
    # a comment only: names the method and the elements, and Live does not try to remake it (remakeStale)
    recipe = ('# per-element fits of %s, method: %s. Not a script: the sum is the \'fluorescence\' result of the '
              'same scans, remade by its own recipe (channels=...); the elements are made again by Fit lines.'
              % (mcaelements_store.elements_words(d), d.method))
    return dict(scans=list(scans), data=arr, columns=cols, label=elements_command(command, d, extra), settings=settings,
                recipe=recipe)


def elements_inputs(flu):
    """The per-element fits' inputs from a FluorescenceResult made with ``elements=True``: ({element: [its spectrum
    at each point]}, {element: [the Xspress3's dead-time factor f per point]}, 1.0 where the files give none), or
    None on a single-element file. The experiment layout's: the core normalised each element as the sum
    (Experiment.fluorescence(elements=True)); the window's series come from elements_series, its widgets' choices."""
    el = getattr(flu, 'elements', None)
    if not el:
        return None
    nums = [int(e) for e in el['numbers']]
    spectra = {e: [np.asarray(s, float) for s in el['spectra'][i]] for i, e in enumerate(nums)}
    f = el.get('dt_factors')
    P = len(flu.spectra)
    dt = {e: ([float(v) for v in np.asarray(f, float)[i]] if f is not None else [1.0] * P)
          for i, e in enumerate(nums)}
    return spectra, dt


def elements_key(spec, scans, flu):
    """The identity of a per-element result made of ``flu``'s spectra (mcaelements_store.make_key): the SPEC file,
    the scans, the elements, a digest of each point's sum."""
    from . import mcaelements_store
    return mcaelements_store.make_key(spec, sorted(int(s) for s in scans), list(flu.elements['numbers']),
                                      {n + 1: mcaelements_store.spectrum_digest(np.asarray(s, float))
                                       for n, s in enumerate(flu.spectra)})


def elements_point(d, frame, series, strip=False):
    """What the Elements page shows of spectrum ``frame`` (0-based) of the per-element result ``d``: dict(series=
    {element: (x keV, y, sigma)}, each={element: I, dI, flag, centre_offset, summing_cost, result, words},
    combined={I, dI}, sum_result), or None where ``d`` has no point of it. ``series``: {element: that point's
    spectrum}; ``strip``: the escapes stripped, as Fit lines strips them."""
    hit = np.nonzero(np.isclose(d.frame, frame + 1))[0]
    if not len(hit):
        return None
    j = int(hit[0])
    if strip:               # as the sum's spectra are shown, the escapes stripped as Fit lines strips them
        series = {e: fluorescence.strip_escape(s) for e, s in series.items()}
    each = {e: {key: (g[key][j] if key != 'flag' else int(g[key][j]))
                for key in ('I', 'dI', 'flag', 'centre_offset', 'summing_cost')}
            for e, g in d.each.items() if e in series}
    for e, g in each.items():            # the fits themselves, kept in memory by Fit lines (None after a reopen)
        res = d.each[e].get('results')
        g['result'] = res[j] if res is not None and j < len(res) else None
        words = d.each[e].get('words')      # the fit code's words for this point (none after a reopen)
        g['words'] = list(words[j]) if words is not None and j < len(words) else []
    tot = getattr(d, 'total_results', None)
    return dict(series=series, each=each, combined=dict(I=d.combined_I[j], dI=d.combined_dI[j]),
                sum_result=tot[j] if tot is not None and j < len(tot) else None)


# ---- the Fit check's numbers (mcacheck; #354)
def check_strip(lines_fit, default_escape):
    """Whether the Fit check shows the spectra with the escapes stripped, as the fit saw them (#366): Fit lines'
    escape setting (``lines_fit``, or the options' ``default_escape`` before any fit), 'auto' as it ran."""
    lf = lines_fit or {}
    mode = escape_key(lf.get('strip_escapes', default_escape))
    return mode == 'strip' or (mode == 'auto' and not lf.get('escape_used', False))


def check_base(spectra, frames, qz, scans, k=1000.0, beam_kev=None, qc=None, strip=False):
    """The Fit check's state before any fit: the spectra (keV; ``strip``: the escapes stripped as the fit saw them,
    check_strip), their sum, a label per spectrum ('frame Qz=...'), the elastic and its escape marked
    (``beam_kev``), Qc. ``frames``: 0-based; ``k``: the axis's unit per keV (1: channels)."""
    from .fitcore import xrf_lines
    spectra = [fluorescence.strip_escape(np.asarray(d, float)) if strip else np.asarray(d, float) for d in spectra]
    e_kev = spectra[0][:, 0]
    same = all(len(d) == len(spectra[0]) for d in spectra)
    st = dict(k=k, xlabel='Energy (eV)' if k != 1.0 else 'Channel', e=e_kev,
              sum=np.sum([d[:, 1] for d in spectra], axis=0) if same else spectra[0][:, 1], spectra=spectra,
              labels=['%d Qz=%.4f' % (n + 1, q) for n, q in zip(frames, qz)], scans=list(scans), qz=list(qz),
              fits=[], windows=[], markers=[], qc=qc)
    if beam_kev:
        st['markers'] += [(beam_kev, 'elastic'), (xrf_lines.escape_kev(beam_kev), 'elastic esc')]
        st['markers'] = [m for m in st['markers'] if m[0] is not None]     # no escape below the Si K edge
    return st


def check_fits(st, each, j, rows, x_index, half_kev=0.3, partner_fits=None, target=None, sum_dips=None):
    """The Fit check's state after Fit lines (``st``: check_base's, filled in and returned): the fits ``each`` and
    the line index ``j`` (none: says to run Fit lines), the fit window and the line marked, the result ``rows``
    ([frame, qz, energy, I, dI, I_xeray, dI_xeray]) with a side-band window sum beside them (check_x: against the
    column ``x_index``), the partner line's ratio from ``partner_fits(pl, half, main_fwhm, main_kev)`` ((areas,
    errors) or None; partner_areas) in windows of ±``half_kev``, and the view. ``target``: a pinned Target's family
    (#738 A2, the result's ``lines_fit['target']``): its partner, from the line table, in place of the one nearest the
    line fitted (``fluorescence.partner_line``); where its main line lies more than 0.15 keV from the line fitted,
    ``st['partner_note']`` says so. ``sum_dips``: the result's ``Outcome.sum_dips``; where the sum's model goes
    below zero, ``st['sum_note']`` is panel (a)'s short note on it (``fluorescence.dip_note``; #762's follow-up)."""
    from .fitcore import xrf_lines
    if not each or j is None:
        st['partner_why'] = 'run Fit lines (the reader\'s fit) for the ratio'
        return st
    if sum_dips:
        st['sum_note'] = fluorescence.dip_note(sum_dips)
    st['fits'] = each
    st['j'] = j                     # the line's index in each fit (the Fit check's extra panels, #738 Task 7b)
    main = each[0].peaks[j]
    st['windows'].append((each[0].window[0], each[0].window[1], 'tab:blue', 'fit window'))
    st['markers'] += [(main.centre, 'line'), (xrf_lines.escape_kev(main.centre), 'line esc')]
    st['markers'] = [m for m in st['markers'] if m[0] is not None]         # no escape below the Si K edge
    rows = np.asarray(rows if rows is not None else [], float)
    if rows.ndim == 2 and len(rows) == len(st['spectra']) and rows.shape[1] >= 7:
        net = np.array([fluorescence.window_net(d, *each[0].window)[0] for d in st['spectra']])
        st['rows'] = dict(y=rows[:, 3], dy=rows[:, 4], xeray=rows[:, 5], net=net)
        check_x(st, rows, x_index)
    if target:
        pl = fit_targets.partner(target)
        if pl is not None and abs(pl['main_kev'] - main.centre) > 0.15:
            st['partner_note'] = ("Target %s: its %s (%.4g keV) is %.3g keV from the line fitted at %.4g keV"
                                  % (target, pl['main'], pl['main_kev'], abs(pl['main_kev'] - main.centre),
                                     main.centre))
    else:
        pl = fluorescence.partner_line(main.centre)
    if pl is None and target:
        st['partner_why'] = "Target %s: the line table has no main line or partner for it" % target
    elif pl is None:
        st['partner_why'] = 'no Kα or Lα in the table within 0.15 keV of the line at %.4g keV' % main.centre
    elif st.get('rows') is None:
        st['partner_why'] = 'the result rows no longer match the fits (a merge or an edit)'
    else:
        half = half_kev
        st['markers'].append((pl['partner_kev'], pl['partner']))
        st['windows'].append((pl['partner_kev'] - half, pl['partner_kev'] + half, 'tab:orange',
                              '%s window' % pl['partner']))
        p = partner_fits(pl, half, main.fwhm, main.centre) if partner_fits is not None else None
        if p is None:
            st['partner_why'] = 'the %s fit at %.4g keV gave no number' % (pl['partner'], pl['partner_kev'])
        else:
            a1 = np.array([f.peaks[j].area for f in each])
            e1 = np.array([f.peaks[j].area_err for f in each])
            a2, e2 = p
            with np.errstate(all='ignore'):
                ratio = a2 / a1
                err = np.abs(ratio) * np.hypot(e2 / a2, e1 / a1)
            st['partner'] = dict(pl, ratio=ratio, ratio_err=err, table=fluorescence.table_ratio(pl['element']))
    lo = min([w[0] for w in st['windows']] + [m[0] for m in st['markers']])
    hi = max([w[1] for w in st['windows']] + [m[0] for m in st['markers']])
    st['view'] = (lo - 0.3, hi + 0.3)
    return st


X_NAMES = ('frame', 'qz', 'energy')
X_LABELS = ('Frame', r'$Q_z$ $[\AA^{-1}]$', 'Energy (keV)')


def check_x(st, rows, x_index):
    """Put the x column ``x_index`` (0 frame, 1 Qz, 2 energy) of the result ``rows`` into ``st['rows']``: x, xname,
    xlabel (the MCA tab's x axis box). Nothing without rows."""
    if st.get('rows') is None:
        return st
    i = min(max(int(x_index), 0), 2)
    st['rows'].update(x=np.asarray(rows, float)[:, i], xname=X_NAMES[i], xlabel=X_LABELS[i])
    return st


def partner_areas(spectra, pl, half, main_fwhm, main_kev, lines_fit, default_options):
    """The partner line's areas and errors per spectrum (``spectra``, keV, as fitted), by Fit lines' fit in its own
    window (±``half`` keV about ``pl['partner_kev']``, fluorescence.partner_line), or None when the fit gave no
    number. Its width is held at the main line's fitted width scaled to the partner's energy by the detector model
    (``fluorescence.detector_fwhm``, Fano and noise): in a window of ±0.3 keV, about ±2.5 σ, a free width trades
    against the background and read a Kβ of 0.12 as 0.18 on the synthetic series (#354). ``lines_fit``: Fit lines'
    settings (Outcome.lines_fit); ``default_options``: the Fit options where it has none. Raises one of FAILURES
    when the fit fails (the window catches it)."""
    lf = lines_fit or {}
    o = lf.get('options') or default_options
    noise = lf.get('noise_used', lf.get('noise_kev', 0.12))     # #459: the noise Fit lines used (from the run)
    width = main_fwhm * fluorescence.detector_fwhm(pl['partner_kev'], noise) / fluorescence.detector_fwhm(main_kev,
                                                                                                          noise)
    po = dataclasses.replace(o, centres=(pl['partner_kev'],), n_peaks=1, fwhm=float(width),
                             x_range=(pl['partner_kev'] - half, pl['partner_kev'] + half))
    out = None
    both = fluorescence.fit_line_series(list(spectra), po, poisson=lf.get('poisson', True), detector_width=False,
                                        noise_kev=noise, strip_escapes=lf.get('strip_escapes', True), credible=False)
    if both['each'] and both['j'] is not None:
        out = (np.array([f.peaks[both['j']].area for f in both['each']]),
               np.array([f.peaks[both['j']].area_err for f in both['each']]))
    return out
