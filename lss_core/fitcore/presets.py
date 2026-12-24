"""The MCA fit's presets (LSS_Reader2 #636, the task that puts the MCA fit's options into presets): every choice of
the fit in one dict, the built-in presets, the components the reader builds its tick boxes from, and the options a
preset gives the fits.

The owner, 2026-12-13: "Revamp the fit options to have presets from a drop-down, and all the options in the fitting
preset (every component of the model, including every background component able to be deactivated in any
combination)."

A preset (``SCHEMA_VERSION`` 2) is a JSON-able dict of five sections:

- ``meta``: ``name``, ``kind`` ('built-in' or 'user'), ``version``, ``fitcore`` (the pin it was made with), ``note``,
  and for a built-in its ``id``;
- ``fit`` (since schema 2, LSS_Reader2 #739, piece A of #736, the review of the MCA fit's GUI: one fit model for every
  kind of data): ``model`` (``MODELS``: which sections fit which result) and ``main`` (``MAINS``: the result that is
  the scan's main one; both are always saved). A preset of schema 1 reads as 'two-models' and 'sum', which is what the
  reader did before: the sum by Fit lines' fit, each element by the per-element fit;
- ``sum``: Fit lines' fit of the window's sum (``fluorescence.fit_line_series``): ``shape`` (``SHAPES``; since
  LSS_Reader2 #739 step 2 also the per-element fit's core, ``ElementsOptions.core``), ``terms``
  (its background, any subset of ``TERMS``), ``half_width_kev`` (0: the window's own), ``fixed_fwhm_kev`` (0: fitted),
  ``width`` (``WIDTHS``: where the line's width comes from), ``noise_kev`` (the detector's; these three, with
  ``width.from_run``, are the per-element fit's width too since LSS_Reader2 #739 step 3: ``ElementsOptions.width``,
  ``to_options``), ``escape``
  (``ESCAPES``), ``n_peaks``, ``max_peaks``, ``min_prominence``, ``fix_centres``;
- ``line``: the per-element fit's line (``elements.fit_elements``): ``tail`` and ``step``, each ``{'on', 'held'}``
  (held: fitted on the series' sums and held at each point; else free at each point), ``pull_centre_ev``,
  ``pull_fwhm_ev`` (each 0: no pull on it), ``fwhm_bounds_kev``;
- ``background``: the per-element fit's background: ``source`` (``SOURCES``), ``terms`` (any subset of ``TERMS``,
  none included), and ``scatter``: ``on``, its parts ``elastic`` and ``compton`` (each held or not; both are always
  sized), ``rate_blur`` with ``detector`` (one of ``DETECTORS``) or ``law_file`` (a ``scatter.RateLaw`` saved by
  ``RateLaw.to_json``; where both are given the file wins), and ``other_lines`` (``OTHER_LINES``: 'family', the line's family's other lines sized beside
  the scatter, or 'none').

The scan supplies the rest: the line picked and its window, each point's beam energy, the edge, the dead-time factors
and the rates. ``to_options`` joins the two.

**``OPTIONS`` lists every choice a preset holds**, one ``Option`` row each: its path, its kind, its default (built-in
``gauss``'s), what it allows, the part of the Fit options panel it belongs to (``PARTS``) and a short label.
``validate`` reads its rules from the rows. A new choice is a new row with the code that applies it, in the same pull
request: no row is carried without its effect. The panel builds its controls from the rows (#738, B of #736). **A row
needs no new schema**, even one that opens a section of its own: a preset saved before the row reads it at its
default, without a word (only the sections a schema always had are said when missing, ``SECTION_SINCE``), and a key
this reader has no row for is left out, so a preset from a later reader reads too.

**Rung 0, built-in ``fit-lines``** (model 'fit-lines'), is Fit lines' fit alone, the reader's sum fit before
LSS_Reader2 #632's ladder: ``to_options`` gives it the reader window's sum options bit for bit, as ``gauss``.

**Any combination is a fit.** Where a combination cannot be fitted as asked (the scatter without beam energies or with
beam energies in eV, an edge outside 0 to 200 keV, the rate blur without a law or rates, a scale over a background of no
term), ``to_options`` says so in its words and fits what it can, and the fit's notes say so again: a fit never refuses
(the owner's rule). A shipped law table that cannot be read leaves ``DETECTORS`` empty rather than stopping the import
(its own test fails instead). The sum fit's background and the per-element one each take any set of their terms
(``peaks.FitOptions.terms``, ``ElementsOptions.terms``): curvature without the slope, say. A set that is a whole
polynomial order is passed as that order (``peaks.BACKGROUNDS``), bit for bit the fit of before.

The schema's keys and values, the built-ins, their labels, and the components' names, labels, groups, params and
parents are those of the reader's stand-in (``lss_core/mcapresets.py``, from LSS_Reader2 #643, gui man's pull request
that put the presets panel into the reader), but for built-in tail-scatter-rate's detector: here it is
``DEFAULT_DETECTOR``, the shipped law it names. The stand-in reads ``BUILT_IN``, ``COMPONENTS``, ``DETECTORS``,
``DEFAULT`` and ``TODAY`` from here; once this is synced, gui man's panel is to read this module itself (his word on
LSS_Reader2 #636). Not the stand-in's: the tooltips and ``BUILT_IN_TIPS`` (fitcore's own, saying what it fits), the scatter's ``needs`` (the beam energies only: without an edge the scatter's shape comes from the
series' points above the line), ``from_json`` (it gives the preset and its words) and ``to_json`` (it validates first
and indents). Built-in ``gauss`` (``TODAY``) is the fit before LSS_Reader2 #632's ladder of line
models: ``to_options`` gives the reader's window's sum options and ``ElementsOptions()``'s, bit for bit. ``DEFAULT``,
'tail-scatter', is the reader's per-element default since LSS_Reader2 #640 (the pull request that made rung 3 + 4 the
default, the owner's choice of 2026-12-13): the tail shape with the scatter peak held, rungs 3 and 4.
"""
import copy
import json
import math
from collections import namedtuple
from dataclasses import replace

import numpy as np

from . import peaks
from . import pinned as pinning
from . import scatter as scatter_model
from . import target as targets
from .elements import ElementsOptions, SCATTER_PARTS

SCHEMA_VERSION = 2
TERMS = ('constant', 'slope', 'curvature', 'cubic')
# the fit section (schema 2, LSS_Reader2 #739): which sections fit which result, and the scan's main result
MODELS = {'two-models': "the sum by Fit lines' fit (the sum section: the series' shape, then each point's area), each "
                        "element and Combined by the per-element fit (the line and background sections); the reader's "
                        "fit before schema 2",
          'fit-lines': "rung 0: Fit lines' fit alone (the sum section); no element is fitted",
          'per-element': "rungs 1 to 5: the sum at each point, each element and Combined, all by the per-element fit "
                         "(the line and background sections), seeded by the sum section's fit of the series' sum"}
MAINS = {'sum': "the sum's fit",
         'combined': "Combined, the elements' fits added, where the file has two elements or more; else the sum's fit"}
LEGACY_TERMS = {'none': (), 'constant': ('constant',), 'linear': ('constant', 'slope'),
                'quadratic': ('constant', 'slope', 'curvature'), 'cubic': ('constant', 'slope', 'curvature', 'cubic')}
SHAPES = ('gaussian', 'lorentzian', 'pseudo-voigt')
WIDTHS = {'auto': None, 'detector': True, 'sum': False}                  # fit_line_series' detector_width
# the per-element fit's width for each (ElementsOptions.width, #739 step 3): 'auto' is its fit of today, the width
# pulled toward the series fit's; a fixed FWHM above 0 holds it there unless the width is the detector's, as in Fit lines
ELEMENT_WIDTHS = {'auto': 'pulled', 'detector': 'detector', 'sum': 'sum'}
ESCAPES = {'none': False, 'strip': True, 'auto': 'auto', 'fit': 'fit'}   # fit_line_series' strip_escapes
SOURCES = ('own', 'scale', 'held')
OTHER_LINES = ('family', 'none')


def _detectors():
    """(the detectors with a shipped count-rate law (rung 5), sorted; the default among them or None). ``((), None)``
    where the shipped table cannot be read: ``scatter.shipped_rate_laws`` raises on a bad one (and its test fails),
    but the reader still starts, its rate blur saying that no law ships."""
    try:
        return tuple(sorted(scatter_model.shipped_rate_laws())), scatter_model.shipped_default_detector()
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return (), None


# rung 5's shipped laws (LSS_Reader2 #630: the 15-ID-C seven-element detector's two), and the one built-in
# tail-scatter-rate names; a law_file serves any other detector
DETECTORS, DEFAULT_DETECTOR = _detectors()

DEFAULT = 'tail-scatter'
TODAY = 'gauss'


def _today():
    """Built-in ``gauss``: the fit before LSS_Reader2 #632's ladder of per-element line models. Its numbers are the
    reader window's (the sum: Fit lines' ``FitOptions(background='quadratic', n_peaks=1)``, a 0.12 keV noise, the escape
    stripped) and ``ElementsOptions()``'s (a test holds them equal), but for the family's lines: since the owner's
    choice of 2026-12-19 (LSS_Reader2 #739 (c), card s99) every built-in fits them, 'window' with free ratios, in the
    per-element fit and Fit lines' sum fit alike, where ``ElementsOptions()`` and Fit lines' own defaults fit none (the
    numbers are the same where the series' sum shows none of the family's groups, card s99's flag). A shape that is off is 'held', the reader's only mode before LSS_Reader2 #636 (the
    task that puts the MCA fit's options into presets)."""
    return {
        'meta': {'name': 'gauss', 'kind': 'built-in', 'version': SCHEMA_VERSION, 'fitcore': '', 'note': '',
                 'id': 'gauss'},
        'sum': {'shape': 'gaussian', 'terms': list(LEGACY_TERMS['quadratic']), 'half_width_kev': 0.0,
                'fixed_fwhm_kev': 0.0, 'width': 'auto', 'noise_kev': 0.12, 'escape': 'strip', 'n_peaks': 1,
                'max_peaks': 3, 'min_prominence': 5.0, 'fix_centres': False},
        'line': {'tail': {'on': False, 'held': True}, 'step': {'on': False, 'held': True},
                 'pull_centre_ev': 15.0, 'pull_fwhm_ev': 15.0, 'fwhm_bounds_kev': [0.03, 0.5],
                 'free_share': False, 'free_length': False, 'free_step': False, 'pull_share': 0.5,
                 'pull_length_ev': 0.0, 'pull_target': 'held', 'centre': 'pulled'},
        'background': {'source': 'own', 'terms': ['constant', 'slope'],
                       'scatter': {'on': False, 'elastic': False, 'compton': False, 'rate_blur': False,
                                   'detector': None, 'law_file': None, 'other_lines': 'family'}},
        'fit': {'model': 'two-models', 'main': 'sum'},
        # the Fit setup tab's other rows (LSS_Reader2 #738, B of #736; A1b): today's values, so that every built-in
        # fits as before. The rows that may come from the file hold a mode (A1c, ``pinned``): from file here
        'code': {'fitting': 'reader', 'legacy_dialog': False},
        'beside': {'pymca': 'off', 'pymca_snip_kev': 0.15, 'pymca_lines': 'main'},
        'target': {'family': dict(pinning.FILE)},
        # the family's lines: on since the owner's choice of 2026-12-19 (#739 (c), card s99: without them the
        # defaults read a line low where its family has a group just past the window's top)
        'family': {'mode': 'window', 'ratios': 'free'},
        'window': {'mode': 'fixed', 'range_kev': dict(pinning.FILE)},
        'peaks': {'centres_kev': dict(pinning.FILE)},
        # rate_law: width law C (LSS_Reader2 #739; the owner, 2026-12-21: "Just make it optional, and on by default")
        'width': {'from_run': True, 'rate_law': True},
        'statistics': {'weights': 'poisson', 'recommend': False, 'fallback': True, 'limits': True,
                       'line_test': 'off', 'fallback_core': 'preset'},
        'corrections': {'pileup': 'auto', 'tau_us': 0.0, 'sigma_tau_us': 0.0},
        'escape': {'scale': 'scan'},
        'checks': {'elements': True, 'partner_ev': 300.0, 'merge_fraction': 0.1},
        'strip': {'elements': dict(pinning.FILE), 'normalise': 'Monc', 'calibration': dict(pinning.FILE),
                  'monitor_rule': 1, 'align': 'off'},
    }


LABELS = {'fit-lines': "Fit lines, the reader's sum fit (rung 0)",
          'gauss': 'Gaussian, straight background (rung 1)', 'gauss-step': 'Gaussian + step',
          'tail': 'Tail (Hypermet)', 'gauss-scatter': 'Gaussian, scatter held',
          'tail-scatter': 'Tail, scatter held (default at the release)',
          'tail-scatter-rate': 'Tail, scatter held with the rate blur'}

BUILT_IN_TIPS = {
    'fit-lines': ("Rung 0: Fit lines' fit alone, the reader's sum fit before LSS_Reader2 #632's ladder of line models. "
                  "The series' sum fixes the line's shape (Gaussian peaks on a quadratic background, the Si escape "
                  "stripped), then each point's area is fitted with that shape, with Fit lines' line test, fallback "
                  "and width error. No element is fitted. Its numbers are Fit lines' of before, bit for bit."),
    'gauss': ("Rung 1 of LSS_Reader2 #632's ladder of line models, the fit before it: Gaussian peaks on a quadratic "
              "background in the sum fit, and in the per-element fit a Gaussian on a straight background, with no "
              "tail, step or scatter held. On the known-truth study's synthetic scans its area read 1.45 % low with "
              "the scatter left to the background (median; docs/studies/scatter_ladder/)."),
    'gauss-step': ("Rung 2: a Gaussian with a step on its low side (a photon absorbed in the detector's front layer "
                   "loses a random part of its charge; the step is not in the area), fitted on the series' sums and "
                   "held at each point. On strong lines in the per-element study (gidder's private cards s45 to s49, "
                   "derived numbers) its area read -0.7 to -5 % against the tail shape's (medians by rate band; the "
                   "Gaussian's -0.01 to -0.7 %), so it is there to show what the step does."),
    'tail': ("Rung 3, the Hypermet shape: a Gaussian core, a low-side tail (charge lost in the detector; in the area) "
             "and a step, fitted on the series' sums and held at each point, but for the tail's length: free at each "
             "point and pulled 10 eV toward each element's own law in its count rate, from a first pass (#773, the "
             "owner's choice of 2026-12-19; one more pass). The best of the three rungs studied on "
             "strong lines (median chi2/dof by rate band 1.2 to 4 where the Gaussian's ran 11 to 250). Its stated "
             "errors run large on real scans, and its centre is the core's: compare areas, not centres."),
    'gauss-scatter': ("Rungs 1 and 4: a Gaussian on a straight background, with the elastic and Compton scatter held "
                      "under it: the scatter's shape fitted where there is no line (below the edge), sized at each "
                      "point away from the line, and held as a fixed term (its own error is not in the line's). "
                      "Needs the points' beam energies. On the synthetic study it read the area +0.55 % (median); it "
                      "seems to take part of the line's own tail."),
    'tail-scatter': ("Rungs 3 and 4, the reader's per-element default since LSS_Reader2 #640 (the pull request that "
                     "made it the default): the tail shape (its length pulled toward its law, as Tail's) with the "
                     "scatter held. The closest to the truth on the "
                     "synthetic study (the area -0.10 % median); there its stated errors were about 20 % small (pull "
                     "SD 1.2), while on real scans they ran large. Without the beam energies it holds no scatter and "
                     "says so (rung 3). The scatter takes about half a minute a scan (two real scans, after "
                     "xrf-fitbench #56 made its fits about 1.5 times faster)."),
    'tail-scatter-rate': ("Rungs 3 and 5: as tail-scatter, with the scatter blurred by the detector's count-rate law "
                          "between the shape's points and each point. Needs a rate law (a detector's or a file) and "
                          "the rates; without them it fits as tail-scatter and says so. It names the 15-ID-C "
                          "seven-element detector's law fitted below the edge (LSS_Reader2 #630): on held-out "
                          "below-edge spectra above 0.2 Mcps that law fit the scatter's low side better than the "
                          "model's law in 108 of 118 and took its bias in the line's window from +6 % to 0 (medians); "
                          "at 0.1 to 0.2 Mcps its median |bias| there was the larger (8.4 % against 6.7 %). Its rows "
                          "run to 0.42 Mcps added per element, held flat beyond; for another detector, give a law "
                          "file."),
}


def _make_built_ins():
    gauss = _today()
    rung0 = copy.deepcopy(gauss)
    rung0['fit']['model'] = 'fit-lines'
    step = copy.deepcopy(gauss)
    step['line']['step'] = {'on': True, 'held': True}
    tail = copy.deepcopy(gauss)
    tail['line']['tail'] = {'on': True, 'held': True}
    tail['line']['step'] = {'on': True, 'held': True}
    # #773, the owner's answer of 2026-12-19: the tail's length freed at each point and pulled 10 eV toward each
    # series' own law in its rate (card s93; card s109: its far single points gone on today's code); tail-scatter
    # and tail-scatter-rate take it from here
    tail['line'].update(free_length=True, pull_length_ev=10.0, pull_target='law')
    gs = copy.deepcopy(gauss)
    gs['background']['scatter'].update(on=True, elastic=True, compton=True, other_lines='family')
    ts = copy.deepcopy(tail)
    ts['background'] = copy.deepcopy(gs['background'])
    tsr = copy.deepcopy(ts)
    tsr['background']['scatter'].update(rate_blur=True, detector=DEFAULT_DETECTOR)
    out = []
    # rungs 1 to 5 keep 'two-models' and the sum as the main result: what the reader's window does until #739's step 9
    # (the readers of the result) moves them, with its OUTPUT_DECISIONS row
    for pid, p in (('fit-lines', rung0), ('gauss', gauss), ('gauss-step', step), ('tail', tail),
                   ('gauss-scatter', gs), ('tail-scatter', ts), ('tail-scatter-rate', tsr)):
        p['meta'] = {'name': pid, 'kind': 'built-in', 'version': SCHEMA_VERSION, 'fitcore': '', 'note': LABELS[pid],
                     'id': pid}
        out.append(p)
    return out


BUILT_IN = _make_built_ins()

# the stand-in's components (names, labels, groups, parents, params); the tooltips and the scatter's needs are
# fitcore's own (module docs)
COMPONENTS = [
    {'name': 'fit', 'label': 'Model and main result', 'group': 'fit',
     'tooltip': "Which fit makes which result, and which result is the scan's main one (both are always saved). "
                "Two models: the sum by Fit lines' fit, each element by the per-element fit (the reader's fit before "
                "schema 2). Fit lines: rung 0, the sum alone. Per-element: the sum at each point and each element by "
                "the per-element fit.",
     'params': ['fit.model', 'fit.main'], 'needs': [], 'parent': None},
    {'name': 'sum', 'label': 'Sum fit', 'group': 'sum',
     'tooltip': "How Fit lines fits the window's sum: the peaks' shape, the background's terms (any set of "
                "them: a curvature without the slope, say; the terms left out are held at 0), the window's "
                "half-width, a fixed FWHM, where the width comes from, the detector's noise, the Si escape, and how "
                "many peaks to look for.",
     'params': ['sum.shape', 'sum.terms', 'sum.half_width_kev', 'sum.fixed_fwhm_kev', 'sum.width', 'sum.noise_kev',
                'sum.escape', 'sum.n_peaks', 'sum.max_peaks', 'sum.min_prominence', 'sum.fix_centres'],
     'needs': [], 'parent': None},
    {'name': 'line', 'label': 'Line model', 'group': 'line',
     'tooltip': "The shape of each element's line in the per-element fits: a Gaussian core, always, with the tail "
                "and the step each on or off, and each held (fitted on the series' sums, then held at each point) or "
                "free at each point.",
     'params': [], 'needs': [], 'parent': None},
    {'name': 'line.tail', 'label': 'Tail', 'group': 'line',
     'tooltip': "A low-side tail on the line, from charge lost in the detector (rung 3 of LSS_Reader2 #632's "
                "ladder): its share of the line (0 to 0.8) and its length (5 to 500 eV), in the area; with or without "
                "the step. Held: fitted on the series' sums and held at each point (the owner's choice, 2026-12-11); "
                "free: fitted at each point, where it trades with the background (in the per-element study, card s48, "
                "it ran to its limit in 30 to 62 % of free fits, by shape). Its stated errors run large on real "
                "scans, and the line's centre is the core's: compare areas, not centres.",
     'params': ['line.tail', 'line.tail.on', 'line.tail.held'], 'needs': [], 'parent': 'line'},
    {'name': 'line.step', 'label': 'Step', 'group': 'line',
     'tooltip': "A step under the line, not in the area (a photon absorbed in the detector's front layer loses a "
                "random part of its charge): its height per keV as a share of the line (0 to 1). Held or free as the "
                "tail. Where it fits to its bound of 0 the notes say \"at its bound: step\".",
     'params': ['line.step', 'line.step.on', 'line.step.held'], 'needs': [], 'parent': 'line'},
    {'name': 'line.pull', 'label': 'Pulls', 'group': 'line',
     'tooltip': "A soft pull of the line's centre and FWHM toward the series' sum's where the line is weak, in eV "
                "(each 0: no pull on it); the default 15 eV moves a strong line's area by far less than its error. "
                "And the FWHM's bounds in keV.",
     'params': ['line.pull_centre_ev', 'line.pull_fwhm_ev', 'line.fwhm_bounds_kev'], 'needs': [],
     'parent': 'line'},
    {'name': 'background', 'label': 'Background', 'group': 'background',
     'tooltip': "The per-element background. Source: each element its own ('own'), the sum's times a fitted scale "
                "('scale'), or the sum's times a held scale, the element's share of the side bands, with the sum's "
                "background error carried ('held'). Terms: any of constant, slope, curvature and cubic, in any "
                "combination, none included; the sum at each point is fitted with the same terms. With no term "
                "there is nothing to scale, and the words say so.",
     'params': ['background.source', 'background.terms'], 'needs': [], 'parent': None},
    {'name': 'background.scatter', 'label': 'Scatter held', 'group': 'background',
     'tooltip': "Hold the elastic and Compton scatter peaks under the line, so that they neither hide nor mimic it "
                "(rung 4 of LSS_Reader2 #632's ladder): the scatter's shape fitted where there is no line (the points "
                "more than 30 eV below the edge, else the series' own points above the line), sized at each point "
                "away from the line, and held as a fixed term; its own error is not in the line's. Both parts are "
                "always sized; the ticks choose which are held. Other lines 'family' sizes the line's family's other "
                "lines beside the scatter; 'none' leaves out those the scatter's built-in K and L lines lack, so they "
                "are read as scatter. The rate blur "
                "(rung 5) blurs the held scatter by a count-rate law, a detector's shipped one or a file of your own, "
                "between the shape's points and each point; without a law or the rates it is left out, and the words "
                "say so. Two laws ship, both the 15-ID-C seven-element detector's: fitted below the edge "
                "(LSS_Reader2 #630; the default, rows to 0.42 Mcps added per element) and fitted on the model above "
                "the edge (LSS_Reader2 #565; the one before #630, rows to 1.19 Mcps). Where a law file and a "
                "detector are both given, the file's law is used. About half a minute a scan.",
     'params': ['background.scatter', 'background.scatter.on', 'background.scatter.elastic',
                'background.scatter.compton', 'background.scatter.rate_blur', 'background.scatter.detector',
                'background.scatter.law_file', 'background.scatter.other_lines'],
     'needs': ["the points' beam energies"], 'parent': 'background'},
]

PresetOptions = namedtuple('PresetOptions', 'sum elements words fit extra window')
PresetOptions.__doc__ = """What ``to_options`` gives: ``sum``, the keywords for ``fluorescence.fit_line_series``
(``options``, a ``peaks.FitOptions``; ``detector_width``, ``noise_kev``, ``strip_escapes``); ``elements``, an
``elements.ElementsOptions``; ``words``, what was not fitted as asked, and why; ``fit``, the preset's fit section
(``model``, ``main``): which of the two a result comes from, and the scan's main result;
``extra``, ``fit_line_series``' other keywords the preset sets (``EXTRA_KEYS``: ``poisson``, ``width_from_run``,
``fallback``, ``limits_when_refused``, ``family``, ``target``; and ``family_lines``, ``family_ratios``: the family's
groups in Fit lines' sum fit, under 'window', #739 (c)); ``window``, the settings the window applies around the fits, by
path (``WINDOW_PATHS``: PyMca beside, the legacy dialog, the recommender, the pile-up correction, the escape's scale,
the checks and the Data strip)."""

# the Fit options panel's coarse parts (main man's scoping of LSS_Reader2 #736, comment 7811816484), kept beside the
# Fit setup tab's parts (``TABS``, B's spec #738): the model and main result, the model's components, the data's
# choices, the scan's inputs with their overrides, the advanced settings
PARTS = {'result': 'Model and main result', 'model': 'Model', 'data': 'Data', 'inputs': 'Inputs',
         'advanced': 'Advanced'}
# the Fit setup tab's parts in its order (B's spec, docs/superpowers/specs/2026-12-17-mca-fit-setup-design.md,
# "Parts and controls"), and the Data strip above every MCA sub-tab ('strip'). A part may have no row yet (Target,
# Inputs): its rows come with the code that applies them (A2)
TABS = {'preset': 'Preset', 'target': 'Target', 'family': 'Family lines', 'window': 'Window', 'inputs': 'Inputs',
        'peaks': 'Peaks and centres', 'line': 'Line', 'width': 'Width', 'escape': 'Escape', 'scatter': 'Scatter',
        'background': 'Background', 'corrections': 'Corrections', 'statistics': 'Statistics',
        'checks': 'Checks and output', 'strip': 'Data strip'}
TIERS = ('main', 'advanced')
# which fit a row acts on today: the sum fit (Fit lines' fit, the sum section), the per-element fit, both, or neither
# (a check or an output setting). The owner's ruling of 2026-12-17 on #739 ("every option should combine with every
# other, one engine") makes every fit row act on both once the one engine lands
ACTS_ON = ('sum', 'elements', 'both', 'check')

Option = namedtuple('Option', 'path kind default allowed part label tab tier acts_on filed status',
                    defaults=('preset', 'main', 'both', False, None))
Option.__doc__ = """One choice a preset holds: ``path`` (its keys, joined by dots), ``kind`` ('choice': one of
``allowed``; 'number' or 'integer': ``allowed`` (low, high), either None for no bound, out of range clamped; 'flag':
true or false; 'terms': any subset of ``TERMS``; 'bounds': two numbers, 0 < low < high; 'name': a text or None),
``default`` (built-in ``gauss``'s), ``part`` (one of ``PARTS``), ``label`` (short, for a control), ``tab`` (one of
``TABS``: the Fit setup tab's part, or the Data strip), ``tier`` ('main' or 'advanced': shown, or in the part's
Advanced fold), ``acts_on`` (one of ``ACTS_ON``), ``filed`` (True: the value may come from the file or be pinned, and
is stored as ``{'mode': 'file'}`` or ``{'mode': 'pinned', 'value': v}``, ``v`` of the row's kind; ``pinned``) and ``status`` (None, or why the row cannot act yet: 'engine: …' waits for the one engine of #739, '#751: …'
for a feature not built). Greying for a missing input (no count rates, say) is the window's, not a status."""

ENGINE = 'engine: waits for the one engine (#739, the owner 2026-12-17: every option combines with every other)'
# the elements put on one scale before the sum (#766, fitcore.align): the mechanism is here (mcaelements_fit.series_of's
# shifts_kev); where each element's shifts come from waits for the owner (card s89, the TO-CONSIDER on #766), and the
# window applies it once its Data strip is wired
ALIGN = "#766: the elements' shifts wait for the owner's choice of calibration, then the window's Data strip"
# path, kind, allowed, part, label, tab, tier, acts on, filed, status; in the order validate names its fixes (the
# sections of schema 1 first)
_ROWS = (
    # the shape is the per-element fit's core too since #739 step 2 (the one engine): it acts on both fits
    ('sum.shape', 'choice', SHAPES, 'model', 'Peak shape', 'line', 'main', 'both', False, None),
    ('sum.terms', 'terms', TERMS, 'model', 'Background terms', 'background', 'main', 'sum', False, None),
    ('sum.half_width_kev', 'number', (0.0, None), 'model', "Half-width, keV (0: the window's)", 'window', 'main',
     'sum', False, None),
    # the width's rows set the per-element fit's width too since #739 step 3 (ELEMENT_WIDTHS): they act on both fits
    ('sum.fixed_fwhm_kev', 'number', (0.0, None), 'model', 'Fixed FWHM, keV (0: fitted)', 'width', 'main', 'both',
     False, None),
    ('sum.width', 'choice', tuple(WIDTHS), 'model', 'Width from', 'width', 'main', 'both', False, None),
    ('sum.noise_kev', 'number', (0.0, None), 'model', 'Detector noise, keV', 'width', 'main', 'both', False, None),
    ('sum.escape', 'choice', tuple(ESCAPES), 'model', 'Si escape', 'escape', 'main', 'both', False, None),
    # the series fit's peaks: the per-element fit fits the others too since #739 step 4 (ElementsOptions.peaks
    # 'series' where more than one is asked): they act on both fits
    ('sum.n_peaks', 'integer', (0, None), 'advanced', 'Peaks', 'peaks', 'main', 'both', False, None),
    ('sum.max_peaks', 'integer', (1, None), 'advanced', 'Most peaks', 'peaks', 'main', 'both', False, None),
    ('sum.min_prominence', 'number', (0.0, None), 'advanced', 'Least prominence', 'peaks', 'main', 'both', False,
     None),
    ('sum.fix_centres', 'flag', None, 'advanced', 'Fix centres', 'peaks', 'main', 'both', False, None),
    ('line.tail.on', 'flag', None, 'model', 'Tail', 'line', 'main', 'elements', False, None),
    ('line.tail.held', 'flag', None, 'model', 'Tail held', 'line', 'main', 'elements', False, None),
    ('line.step.on', 'flag', None, 'model', 'Step', 'line', 'main', 'elements', False, None),
    ('line.step.held', 'flag', None, 'model', 'Step held', 'line', 'main', 'elements', False, None),
    ('line.pull_centre_ev', 'number', (0.0, None), 'advanced', 'Centre pull, eV (0: none)', 'line', 'advanced',
     'elements', False, None),
    ('line.pull_fwhm_ev', 'number', (0.0, None), 'advanced', 'FWHM pull, eV (0: none)', 'line', 'advanced',
     'elements', False, None),
    ('line.fwhm_bounds_kev', 'bounds', None, 'advanced', 'FWHM bounds, keV', 'line', 'advanced', 'elements', False,
     None),
    ('line.free_share', 'flag', None, 'advanced', "Tail's share free", 'line', 'advanced', 'elements', False, None),
    ('line.free_length', 'flag', None, 'advanced', "Tail's length free", 'line', 'advanced', 'elements', False,
     None),
    ('line.free_step', 'flag', None, 'advanced', 'Step free', 'line', 'advanced', 'elements', False, None),
    ('line.pull_share', 'number', (0.0, 1.0), 'advanced', "Pull's share flagged above", 'line', 'advanced',
     'elements', False, None),
    ('background.source', 'choice', SOURCES, 'model', 'Background source', 'background', 'main', 'elements', False,
     None),
    ('background.terms', 'terms', TERMS, 'model', 'Background terms', 'background', 'main', 'elements', False, None),
    ('background.scatter.on', 'flag', None, 'model', 'Scatter held', 'scatter', 'main', 'elements', False, None),
    ('background.scatter.elastic', 'flag', None, 'model', 'Elastic', 'scatter', 'main', 'elements', False, None),
    ('background.scatter.compton', 'flag', None, 'model', 'Compton', 'scatter', 'main', 'elements', False, None),
    ('background.scatter.rate_blur', 'flag', None, 'model', 'Rate blur', 'scatter', 'main', 'elements', False, None),
    ('background.scatter.detector', 'name', None, 'advanced', "Rate law's detector", 'scatter', 'main', 'elements',
     False, None),
    ('background.scatter.law_file', 'name', None, 'advanced', 'Rate-law file', 'scatter', 'advanced', 'elements',
     False, None),
    ('background.scatter.other_lines', 'choice', OTHER_LINES, 'model', 'Other lines', 'family', 'advanced',
     'elements', False, None),
    ('fit.model', 'choice', tuple(MODELS), 'result', 'Model', 'preset', 'main', 'both', False, None),
    ('fit.main', 'choice', tuple(MAINS), 'result', 'Main result', 'checks', 'main', 'both', False, None),
    # the Fit setup tab's rows (A1b, #738): settings the fit code or the window already has, exposed at today's values
    ('code.fitting', 'choice', ('reader',), 'model', 'Fitting code', 'preset', 'main', 'both', False,
     '#751: PyMca and Larch as the fitting code are not built'),
    ('code.legacy_dialog', 'flag', None, 'model', 'Legacy Fit dialog', 'preset', 'main', 'sum', False, None),
    ('beside.pymca', 'choice', ('off', 'series', 'each'), 'model', 'PyMca beside', 'preset', 'main', 'sum', False,
     None),
    ('beside.pymca_snip_kev', 'number', (0.0, None), 'advanced', "PyMca's SNIP width, keV", 'preset', 'advanced',
     'sum', False, None),
    ('beside.pymca_lines', 'choice', ('main', 'family'), 'advanced', "PyMca's area", 'preset', 'advanced', 'sum',
     False, None),
    # Target (#738 A2 step 1, fitcore.target): from file, each fit path guesses the family as before; pinned, the one
    # family every path takes
    ('target.family', 'choice', targets.FAMILIES, 'model', 'Element and family', 'target', 'main', 'both', True,
     None),
    # the family's lines (#739 step 4): 'edge' on both fits (Fit lines' sum fit by its own rule, #365); 'window' on both
    # since #739 (c)'s second part (the sum fit through the engine's line test); the ratios: the per-element fit's,
    # and the sum fit's under 'window'
    ('family.mode', 'choice', ('none', 'edge', 'window'), 'model', "Family's lines", 'family', 'main', 'both', False,
     None),
    ('family.ratios', 'choice', ('table', 'free', 'group'), 'model', 'Ratios', 'family', 'main', 'both', False,
     None),
    ('window.mode', 'choice', ('fixed',), 'model', 'Window', 'window', 'main', 'both', False, ENGINE),
    ('window.range_kev', 'bounds', None, 'model', 'Range, keV (blank: the Range field)', 'window', 'main', 'both',
     True, None),
    ('peaks.centres_kev', 'name', None, 'model', "Centres, keV (blank: the line's)", 'peaks', 'main', 'both', True,
     None),
    ('width.from_run', 'flag', None, 'advanced', 'Noise from the elastic', 'width', 'advanced', 'both', False, None),
    # width law C (#739; the owner, 2026-12-21: "Just make it optional, and on by default it seems to generally
    # improve"): on, a held width grows with the count rate (fit_line_series' and ElementsOptions' width_law); off,
    # it is held as before the law
    ('width.rate_law', 'flag', None, 'model', 'Line width follows the count rate', 'width', 'main', 'both', False,
     None),
    ('statistics.weights', 'choice', ('poisson', 'data'), 'model', 'Weights', 'statistics', 'main', 'both', False,
     None),
    ('statistics.recommend', 'flag', None, 'model', 'Method from the conditions', 'statistics', 'main', 'sum', False,
     None),
    # Fit lines' fallback and limits; since #739 step 9's Line test row the per-element fit's too, with it on
    ('statistics.fallback', 'flag', None, 'advanced', 'Fallback (elements: with the line test on)', 'statistics',
     'advanced', 'both', False, None),
    ('statistics.limits', 'flag', None, 'advanced', 'Limits where the line is not used (elements: with the line test on)',
     'statistics', 'advanced', 'both', False, None),
    ('corrections.pileup', 'choice', ('auto', 'on', 'off'), 'model', 'Pile-up', 'corrections', 'main', 'both',
     False, None),
    ('corrections.tau_us', 'number', (0.0, 10.0), 'model', "Pile-up tau, us (0: the detector's)", 'corrections',
     'main', 'both', False, None),
    ('corrections.sigma_tau_us', 'number', (0.0, None), 'model', "Its error, us (0: the detector's)",
     'corrections', 'main', 'both', False, None),
    ('escape.scale', 'choice', ('scan', 'reed-ware'), 'model', "Escape's scale", 'escape', 'main', 'both', False,
     None),
    ('checks.elements', 'flag', None, 'model', 'Per-element fits', 'checks', 'main', 'elements', False, None),
    ('checks.partner_ev', 'number', (50.0, 2000.0), 'model', 'Fit check partner, eV', 'checks', 'main', 'check',
     False, None),
    ('checks.merge_fraction', 'number', (0.0, 1.0), 'model', 'Merge window (x the grid step)', 'checks', 'main',
     'check', False, None),
    ('strip.elements', 'name', None, 'data', 'Elements summed (blank: all)', 'strip', 'main', 'both', True, None),
    ('strip.normalise', 'choice', ('Monc', 'Monc Photons', 'Monb', 'Mond', 'None'), 'data', 'Normalise', 'strip',
     'main', 'both', False, None),
    ('strip.calibration', 'name', None, 'data', 'Calibration (blank: the file\'s)', 'strip', 'main', 'both', True,
     None),
    ('strip.monitor_rule', 'integer', (0, 3), 'data', 'Monitor rule (MCA)', 'strip', 'main', 'both', False, None),
    ('strip.align', 'choice', ('off', 'on'), 'data', 'Align the elements before summing', 'strip', 'main', 'both',
     False, ALIGN),
    # the one engine's fields (#739 step 9a, pull request #804; the window's rows in step 9), each at today's value:
    # the pull on a freed tail length (#773, ElementsOptions.shape_pull, shape_pull_target), the line test
    # (ElementsOptions.line_test; 'nocheck' is internal, no choice) and the fallback's core (fallback_core)
    ('line.pull_length_ev', 'number', (0.0, None), 'advanced', "Tail length's pull, eV (0: none)", 'line',
     'advanced', 'elements', False, None),
    ('line.pull_target', 'choice', ('held', 'law'), 'advanced', "Tail length pulled toward", 'line', 'advanced',
     'elements', False, None),
    # the line's centre at each point (ElementsOptions.centre, #739 step 7; the row: the owner's answers of 2026-12-19,
    # #739 comment 7879611576, and of 2026-12-20, mockup m05a: these two only): pulled toward the series fit's
    # (today's) or held at the series' fit (its centre at every point)
    ('line.centre', 'choice', ('pulled', 'held'), 'advanced', "Line's centre", 'line', 'advanced', 'elements', False,
     None),
    ('statistics.line_test', 'choice', ('off', 'on'), 'advanced', 'Line test', 'statistics', 'advanced', 'elements',
     False, None),
    ('statistics.fallback_core', 'choice', ('gaussian', 'preset'), 'advanced', "Fallback's core", 'statistics',
     'advanced', 'elements', False, None),
)


def _leaf(d, path):
    for k in path.split('.'):
        d = d[k]
    return d


#: a note for one choice of a row that acts on both fits where that choice acts on one only (#767's interim labels:
#: they say what today's code does); the Fit setup tab shows it beside the choice
CHOICE_NOTES = {('line.pull_target', 'law'): 'one more pass, about 30 s a scan',
                ('line.centre', 'held'): "at the series' fit",
                ('statistics.line_test', 'on'): "Fit lines' check, fallback and limits",
                ('statistics.fallback_core', 'preset'): 'only where the line test falls back'}
#: rows that are gone, and the word a stored preset that still sets them on gets (``validate``): the value is ignored
REMOVED = {'statistics.scale_errors': "Scale errors by sqrt(chi2/dof): removed on 2026-12-18 (the owner: not "
                                      "legitimate statistics), so it is ignored; the errors are each fit's own"}

OPTIONS = tuple(Option(path, kind, copy.deepcopy(_leaf(_today(), path)), allowed, part, label, tab, tier, acts_on,
                       filed, status)
                for path, kind, allowed, part, label, tab, tier, acts_on, filed, status in _ROWS)
# the rows that came with the Fit setup tab (#738 A1b): only the tab, built from OPTIONS, shows them; the older
# panel's components (COMPONENTS) name the rest
_PATHS = [r[0] for r in _ROWS]
TAB_ONLY = ('line.free_share', 'line.free_length', 'line.free_step', 'line.pull_share') + \
    tuple(_PATHS[_PATHS.index('code.fitting'):])
# fit_line_series' keywords the preset sets beyond the sum's four (PresetOptions.extra), by path
EXTRA_KEYS = {'statistics.weights': 'poisson', 'width.from_run': 'width_from_run', 'width.rate_law': 'width_law',
              'statistics.fallback': 'fallback', 'statistics.limits': 'limits_when_refused', 'family.mode': 'family',
              'target.family': 'target'}
# the rows the window applies around the fits (PresetOptions.window; LSS_Reader2 #738's B1 wires their controls)
WINDOW_PATHS = tuple(o.path for o in OPTIONS
                     if o.tab in ('strip', 'corrections') or o.acts_on == 'check' or o.path in (
                         'code.fitting', 'code.legacy_dialog', 'beside.pymca', 'beside.pymca_snip_kev',
                         'beside.pymca_lines', 'statistics.recommend', 'escape.scale', 'window.mode',
                         'checks.elements'))
# the sections every preset of a schema has, by the schema that brought them: one of them missing is said. A section a
# later row opens is not here: presets saved before it lack it, and read its rows at their defaults without a word
SECTION_SINCE = {'sum': 1, 'line': 1, 'background': 1, 'fit': 2}


def _sections(options):
    return tuple(dict.fromkeys(o.path.split('.')[0] for o in options))


SECTIONS = _sections(OPTIONS)      # the sections OPTIONS fills, besides meta


def rows(tab=None, tier=None, acts_on=None):
    """The ``OPTIONS`` rows of one Fit setup part (``tab``, a key of ``TABS``), tier and fit acted on; None: any."""
    return tuple(o for o in OPTIONS if (tab is None or o.tab == tab) and (tier is None or o.tier == tier)
                 and (acts_on is None or o.acts_on == acts_on))


def set_path(preset, path, value):
    """Set ``preset``'s value at ``path`` (keys joined by dots), making the sections on the way; returns the preset."""
    keys = path.split('.')
    d = preset
    for k in keys[:-1]:
        if not isinstance(d.get(k), dict):
            d[k] = {}
        d = d[k]
    d[keys[-1]] = copy.deepcopy(value)
    return preset


def example_other_value(row):
    """A valid value of ``row`` (an ``Option``) other than its default, for tests and previews; None where the row
    allows no other (a choice of one value, which then has a ``status``)."""
    kind, d, allowed = row.kind, row.default, row.allowed
    if row.filed:
        return pinning.pinned(example_other_value(row._replace(default=None, filed=False)))
    if kind == 'choice':
        return next((v for v in allowed if v != d), None)
    if kind in ('number', 'integer'):
        lo, hi = allowed
        for v in (d + 1, d * 2, (lo + hi) / 2.0 if lo is not None and hi is not None else None, lo, hi):
            if v is None:
                continue
            v = min(max(v, lo if lo is not None else v), hi if hi is not None else v)
            v = int(round(v)) if kind == 'integer' else float(v)
            if v != d:
                return v
        return None
    if kind == 'flag':
        return not d
    if kind == 'bounds':
        return [1.0, 2.0] if d is None else [d[0] * 1.5, d[1] * 0.8]
    if kind == 'terms':
        return list(d[:-1]) if d else ['constant']
    if kind == 'name':
        return '1'
    raise ValueError('option %s: unknown kind %r' % (row.path, kind))


def numbers(text, what, words, count=None):
    """The numbers in ``text`` ('8.047, 8.905', or a list), a tuple; None for None or blank. Text that does not read
    as numbers (or not ``count`` of them) gives None, the reason in ``words``."""
    if text is None or (isinstance(text, str) and not text.strip()):
        return None
    try:
        parts = text.replace(';', ',').split(',') if isinstance(text, str) else list(text)
        out = tuple(float(t) for t in parts if str(t).strip())
        if not out or any(not math.isfinite(v) for v in out) or (count is not None and len(out) != count):
            raise ValueError
    except (TypeError, ValueError, AttributeError):
        words.append('%s %r is not %s; taken from the file' % (what, text, 'numbers' if count is None
                                                                else '%d numbers' % count))
        return None
    return out


def _key(text):
    return str(text).strip().lower()


def built_in(id_or_label):
    """A deep copy of the built-in preset with this id or label (any case), or None."""
    k = _key(id_or_label)
    for p in BUILT_IN:
        pid = p['meta']['id']
        if k in (_key(pid), _key(LABELS[pid])):
            return copy.deepcopy(p)
    return None


# ------------------------------------------------------------------------------------------------ validation
def _num(value, default, words, what, lo=None, hi=None, integer=False):
    try:
        v = float(value)
        if v != v or v in (float('inf'), float('-inf')):
            raise ValueError
        if integer:
            v = int(round(v))
    except (TypeError, ValueError, OverflowError):
        words.append('%s %r is not a number; taken as %g' % (what, value, default))
        return default
    c = v
    if lo is not None and c < lo:
        c = lo
    if hi is not None and c > hi:
        c = hi
    if c != v:
        words.append('%s %g is out of range; taken as %g' % (what, v, c))
    return c


def _choice(value, allowed, default, words, what):
    if value in allowed:
        return value
    words.append('%s %r is not one of %s; taken as %r' % (what, value, ', '.join(map(str, allowed)), default))
    return default


def _flag(value, default, path, words):
    """A bool, the ints 0 and 1, or true/false/yes/no/1/0 (any case); else ``default``, with words."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        k = value.strip().lower()
        if k in ('true', 'yes', '1'):
            return True
        if k in ('false', 'no', '0'):
            return False
    words.append('%s %r is not true or false; taken as %s' % (path, value, default))
    return default


def _terms(value, default, words, what):
    if not isinstance(value, (list, tuple)):
        words.append('%s is not a list; taken as %s' % (what, ', '.join(default) or 'none'))
        return list(default)
    out = []
    for t in value:
        if t not in TERMS:
            words.append('%s: unknown term %r dropped' % (what, t))
        elif t not in out:
            out.append(t)
    return [t for t in TERMS if t in out]


def _section(d, key):
    v = d.get(key) if isinstance(d, dict) else None
    return v if isinstance(v, dict) else {}


def _coerce(row, value, words):
    """``value`` by ``row``'s rules (``Option``), each fix named in ``words``, as schema 1's validation named them."""
    kind, default, path = row.kind, row.default, row.path
    if row.filed:
        return _filed(row, value, words)
    if kind == 'choice':
        return _choice(value, row.allowed, default, words, path)
    if kind in ('number', 'integer'):
        lo, hi = row.allowed
        return _num(value, default, words, path, lo=lo, hi=hi, integer=kind == 'integer')
    if kind == 'flag':
        return _flag(value, default, path, words)
    if kind == 'terms':
        return _terms(value, default, words, path)
    if kind == 'name':
        return None if value in (None, '') else str(value)
    if kind == 'bounds':
        if value is None and default is None:       # a row "from file" (``Option.filed``): None is the file's
            return None
        try:
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                raise ValueError
            lo, hi = sorted(float(x) for x in value)
            if not 0 < lo < hi or hi == float('inf'):
                raise ValueError
            if list(value) != [lo, hi]:
                words.append('%s sorted to %g, %g' % (path, lo, hi))
        except (TypeError, ValueError, OverflowError):
            words.append('%s %r is not two numbers with 0 < low < high; taken as %s' % (
                path, value, 'the file\'s' if default is None else default))
            if default is None:
                return None
            lo, hi = default
        return [lo, hi]
    raise ValueError('option %s: unknown kind %r' % (path, kind))


def _filed(row, value, words):
    """A filed row's stored value (``pinned``, #738 A1c): ``{'mode': 'file'}``, or ``{'mode': 'pinned', 'value': v}``
    with ``v`` read by the row's kind (a calibration keeps its ``detector_id``). A plain value, as A1b stored it, is
    pinned, and a plain None or blank is from file, without a word; anything else is from file, with words."""
    if isinstance(value, dict):
        m = value.get('mode')
        if m == 'file':
            return dict(pinning.FILE)
        if m != 'pinned':
            words.append('%s: mode %r is not from file or pinned; taken from the file' % (row.path, m))
            return dict(pinning.FILE)
        inner, extra = value.get('value'), value.get('detector_id')
    elif value in (None, ''):
        return dict(pinning.FILE)
    else:
        inner, extra = value, None
    said = len(words)
    v = _coerce(row._replace(default=None, filed=False), inner, words)
    if v is None:
        if inner not in (None, '') and len(words) == said:
            words.append('%s: the pinned value is left out; taken from the file' % row.path)
        return dict(pinning.FILE)
    return pinning.pinned(v, None if extra is None else str(extra))


def validate(preset):
    """(a complete preset, words): missing keys taken from today's (built-in ``gauss``), types coerced, values
    clamped, an unknown term dropped, by ``OPTIONS``' rules; each fix named in the words. A shape that is off is
    'held'. The same rules as the reader's stand-in, so that a preset saved there reads the same here. A preset of
    schema 1 has no fit section and reads as 'two-models' and 'sum' (the reader's fit before schema 2), without a
    word; one of a newer schema is read as this one, the words saying so."""
    words = []
    p = preset if isinstance(preset, dict) else {}
    if not isinstance(preset, dict):
        words.append('not a preset (%s); today\'s fit taken' % type(preset).__name__)
    m = p.get('meta') if isinstance(p.get('meta'), dict) else {}
    out = {'meta': {'name': str(m.get('name', '')), 'kind': 'built-in' if m.get('kind') == 'built-in' else 'user',
                    'version': SCHEMA_VERSION, 'fitcore': str(m.get('fitcore', '')), 'note': str(m.get('note', ''))}}
    if 'id' in m:
        out['meta']['id'] = str(m['id'])
    given = m.get('version')         # a version that is not a plain number below a million is no version (schema 1)
    given = given if (isinstance(given, (int, float)) and not isinstance(given, bool)
                      and -1e6 < given < 1e6) else None
    if given is not None and given > SCHEMA_VERSION:
        words.append('made with schema %g, newer than this one (%d): what this one does not know is left out'
                     % (given, SCHEMA_VERSION))
    expected = [sec for sec, since in SECTION_SINCE.items() if since <= (given if given is not None else 1)]
    for sec in expected:
        if isinstance(preset, dict) and not isinstance(p.get(sec), dict):
            words.append(("'%s' is missing" if sec not in p else "'%s' is not a section") % sec +
                         "; taken from today's fit")
    for sec in _sections(OPTIONS):
        out[sec] = {}
    for row in OPTIONS:
        keys = row.path.split('.')
        src, dst = p, out
        for k in keys[:-1]:
            src = _section(src, k)
            dst = dst.setdefault(k, {})
        dst[keys[-1]] = _coerce(row, src.get(keys[-1], row.default) if isinstance(src, dict) else row.default,
                                words)
    for name in ('tail', 'step'):
        if not out['line'][name]['on']:
            out['line'][name]['held'] = True
    for path, why in REMOVED.items():                # #739 step 6: a stored preset that sets a removed row loads
        src = p
        for k in path.split('.'):
            src = src.get(k) if isinstance(src, dict) else None
        if src:
            words.append(why)
    return out, words


def to_json(preset):
    return json.dumps(validate(preset)[0], indent=1, sort_keys=True)


def from_json(text):
    """(the preset in ``text``, validated; words). Text that is not JSON gives today's, the reason in the words."""
    try:
        p = json.loads(text)
    except (TypeError, ValueError) as e:
        out, words = validate({})
        return out, ["not JSON (%s): today's fit taken" % str(e)[:60]] + words
    return validate(p)


# ------------------------------------------------------------------------------------------------ the options
def line_shape(line):
    """(``ElementsOptions.shape``, ``shape_free``) for a preset's ``line`` section: 'gauss', 'gstep', 'gtail' or
    'tail', and False (all held) or the tuple of the names freed at each point: a component not held frees all of
    its own, and a held one frees those its ``free_share``, ``free_length`` or ``free_step`` name (#738)."""
    tail, step = line['tail'], line['step']
    kind = ('tail' if step['on'] else 'gtail') if tail['on'] else ('gstep' if step['on'] else 'gauss')
    free = []
    if tail['on'] and not tail['held']:
        free += ['tail', 'tail_kev']
    elif tail['on']:                     # held, with its share or its length freed one at a time (#738)
        free += [n for n, k in (('tail', 'free_share'), ('tail_kev', 'free_length')) if line.get(k)]
    if step['on'] and (not step['held'] or line.get('free_step')):
        free += ['step']
    return kind, tuple(free) if free else False


def _rate_law(sc, words):
    """The ``scatter.RateLaw`` the preset names, or None with words: its law file's where one is given (a law of
    the user's own wins over the detector's, which built-in tail-scatter-rate names, and the words say so), else its
    detector's; a file that cannot be read falls back to the detector's law, and the words say so. A shipped table
    changed or broken since the import (``DETECTORS`` is read once) leaves no law, with words, rather than raising."""
    if sc['law_file']:
        try:
            with open(sc['law_file'], encoding='utf-8-sig') as fh:
                law = scatter_model.RateLaw.from_json(fh.read())
        except (OSError, ValueError, TypeError) as e:
            words.append('the rate blur: the law file could not be read (%s: %s)%s'
                         % (type(e).__name__, str(e)[:80],
                            "; the detector's shipped law is used instead" if sc['detector'] in DETECTORS else ''))
        else:
            if sc['detector']:
                words.append("the rate blur: the law file's law is used, not the detector %r's" % (sc['detector'],))
            return law
    if sc['detector']:
        if sc['detector'] in DETECTORS:
            try:
                return scatter_model.rate_law_of(sc['detector'])
            except (KeyError, OSError, ValueError, TypeError) as e:
                words.append("the rate blur: the detector %r's shipped law could not be read (%s: %s)"
                             % (sc['detector'], type(e).__name__, str(e)[:80]))
                return None
        words.append("the rate blur: no shipped law for the detector %r (shipped: %s)"
                     % (sc['detector'], ', '.join(DETECTORS) or 'none'))
    elif not sc['law_file']:
        words.append('the rate blur: no detector or law file named')
    return None


def _scan_energies(beam_kev, edge_kev, words):
    """(beam_kev, edge_kev, said) as the scatter may use them: beam energies above 200 (eV, not keV) as None, an edge
    outside 0 to 200 keV as None (the scatter's shape then from the series' points above the line), each with words;
    ``said``: whether the beam's words were given."""
    said = False
    if beam_kev is not None:
        try:
            b = np.asarray(beam_kev, float)
        except (TypeError, ValueError):
            b = np.array([np.nan])
        if not np.any(np.isfinite(b)):
            words.append("the scatter: the points' beam energies are not numbers, so none is held")
            beam_kev, said = None, True
        elif float(np.nanmax(b)) > 200.0:
            words.append("the scatter: the points' beam energies run to %g, which looks like eV (keV wanted), so none "
                         "is held" % float(np.nanmax(b)))
            beam_kev, said = None, True
    if edge_kev is not None:
        try:
            e = float(edge_kev)
        except (TypeError, ValueError):
            e = math.nan
        if not 0.0 < e < 200.0:
            words.append("the scatter: the edge %r is not in keV between 0 and 200, so the scatter's shape comes from "
                         "the series' points above the line" % (edge_kev,))
            edge_kev = None
    return beam_kev, edge_kev, said


def _sum_background(terms):
    """(``FitOptions.background``, ``FitOptions.terms``) for the sum's terms: a whole polynomial order as itself,
    terms None (bit for bit that order's fit), else the lowest order holding them all, with the terms themselves
    (``peaks.FitOptions.terms``: only they are fitted)."""
    for name, ts in LEGACY_TERMS.items():
        if tuple(terms) == ts:
            return name, None
    return ('constant', 'linear', 'quadratic', 'cubic')[max(TERMS.index(t) for t in terms)], tuple(terms)


def to_options(preset, line_options=None, *, beam_kev=None, edge_kev=None, rates=None, scatter_lines=None,
               dt_factors=None, shifts_kev=None, scatter_shapes=None, escape_scale=1.0, family=None,
               file_facts=None):
    """The fits' options for ``preset`` on a scan: a ``PresetOptions`` (``sum``, ``elements``, ``words``, ``fit``,
    ``extra``, ``window``).

    ``line_options``: the scan's ``peaks.FitOptions`` (its line's centres and range; None: the defaults), the preset's
    sum section put into it; ``beam_kev``: each point's beam energy (the scatter needs it); ``edge_kev``: the line's
    absorption edge (the scatter's shape comes from the points more than 30 eV below it; None: from the series' own
    points above the line); ``rates``: the elements' input count rates (elements x points, counts per second; the
    rate blur needs them); ``scatter_lines``: the line's family's other lines for the scatter's sizing window
    (``ElementsOptions.scatter_lines``), used where other lines is 'family'; ``dt_factors``, ``shifts_kev``,
    ``scatter_shapes``, ``escape_scale``: as ``ElementsOptions`` (``escape_scale``: the scan's own factor on Reed's
    fraction, Fit lines' ``fitlines.scan_escape``, #548; used only where the preset strips the escape, #753, and its
    escape's scale is the scan's own); ``family``: the line's family ('Cu K'), for the family's lines at the window's
    edge (None: the preset's Target where pinned, else guessed from the line's centre and the beam,
    ``fluorescence.guess_family``; given, it wins over a pinned Target, and the words say so where they differ);
    ``file_facts``: what is
    known of the file (``pinned.FileFacts``), from which a row on 'from file' takes its suggested value (None: the
    window's own, as before the modes), and against which a pinned value is checked (``pinned.misfit``: the words
    say where it does not fit, and the fit goes on with it). What cannot be fitted as asked is fitted without it, and
    said.

    The sum section's shape is the per-element fit's core too (``ElementsOptions.core``, #739 step 2: one shape for
    both fits), and its width the per-element fit's width (``ElementsOptions.width``, #739 step 3; ``ELEMENT_WIDTHS``):
    'auto' the width pulled toward the series fit's (every built-in's, today's fit), 'sum' held at the series' sums'
    fits, 'detector' held at the detector's (``noise_kev``, or the noise measured from the run's elastic where
    ``width.from_run`` asks it and the beam energies are given), and a fixed FWHM above 0 held there unless the width
    is the detector's (as Fit lines does). The sum section reaches the per-element fit also through the series fit it
    is started from (``line_options``: its window, the pulls' centre and FWHM, the starts): its shape, terms,
    half-width, fixed FWHM, peak search (n_peaks, max_peaks, min_prominence) and fix_centres; its escape sets the
    per-element strip. A pinned range or centres (``window.range_kev``, ``peaks.centres_kev``) replace
    ``line_options``' own. The weights are both fits' (``ElementsOptions.weights``, #739 step 6); no row scales the
    errors by sqrt(chi2/dof) any more (removed in step 6, the owner's ruling of 2026-12-18; a stored preset that sets
    it gets a word, ``REMOVED``).

    **Target** (``target.family``, #738 A2 step 1, ``fitcore.target``): pinned, it is ``extra['target']``, the one
    family every fit path takes (the noise mask's, the scatter gate's and the escape scale's edge, the Fit check's
    partner), and the family whose lines at the window's edge are fitted, with no guess made; its data checks
    (``target.checks``: the scan does not cross its edge, its main line is outside the window) are in the words, and
    the fit goes on with it. From file (every built-in), ``extra['target']`` is None and each path guesses as before;
    a family the file suggests is the window's to show, not a Target."""
    p, words = validate(preset)
    words = list(words)
    s, li, bg, st = p['sum'], p['line'], p['background'], p['statistics']
    base = line_options if line_options is not None else peaks.FitOptions()
    order, sum_terms = _sum_background(s['terms'])
    filed = {}
    for row in OPTIONS:
        if row.filed:
            stored = _leaf(p, row.path)
            why = pinning.misfit(row, stored, file_facts)
            if why:
                words.append('%s, pinned: %s; fitted with it' % (row.label.split(' (')[0], why))
            filed[row.path] = pinning.resolve(row, stored, file_facts)
    pins = {}
    rng = numbers(filed['window.range_kev'], 'window.range_kev', words, count=2)
    if rng is not None:
        pins['x_range'] = tuple(sorted(rng))
    centres = numbers(filed['peaks.centres_kev'], 'peaks.centres_kev', words)
    if centres is not None:
        pins['centres'] = centres
    stored = _leaf(p, 'target.family')
    tgt = pinning.value_of(stored) if pinning.mode(stored) == 'pinned' else None
    fo = replace(base, shape=s['shape'], background=order, terms=sum_terms, n_peaks=s['n_peaks'],
                 max_peaks=s['max_peaks'], min_prominence=s['min_prominence'], window=s['half_width_kev'],
                 fwhm=s['fixed_fwhm_kev'], fix_centres=s['fix_centres'], **pins)
    escape = ESCAPES[s['escape']]
    sum_kw = dict(options=fo, detector_width=WIDTHS[s['width']], noise_kev=float(s['noise_kev']),
                  strip_escapes=escape)

    shape, free = line_shape(li)
    # #773's pull on a freed tail length (ElementsOptions.shape_pull, #739 step 9's row): only where the tail is on
    # and its length free at each point (a pull on a held or absent parameter pulls nothing)
    shape_pull = None
    if li['pull_length_ev'] > 0:
        if shape not in ('gtail', 'tail'):
            words.append("the tail length's pull: the tail is off, so nothing is pulled")
        elif not (free and 'tail_kev' in free):
            words.append("the tail length's pull: the length is held, so nothing is pulled (free it at each point)")
        else:
            shape_pull = {'tail_kev': float(li['pull_length_ev']) / 1000.0}
    if li['pull_target'] == 'law' and shape_pull is None:
        words.append("the tail length pulled toward its law: no pull acts, so nothing is pulled")
    pc, pw = li['pull_centre_ev'], li['pull_fwhm_ev']
    prior = None if pc == 0 and pw == 0 else (pc / 1000.0 if pc else math.inf, pw / 1000.0 if pw else math.inf)
    sc = bg['scatter']
    scatter, law, parts, lines = 'none', None, SCATTER_PARTS, None
    if sc['on']:
        held = tuple(q for q in SCATTER_PARTS if sc[q])
        said = False
        if held:
            beam_kev, edge_kev, said = _scan_energies(beam_kev, edge_kev, words)
        if not held:
            words.append('the scatter: neither part ticked, so none is held')
        elif beam_kev is None:
            if not said:
                words.append("the scatter: the points' beam energies are not known, so none is held")
        else:
            scatter, parts = 'model', held
            lines = scatter_lines if sc['other_lines'] == 'family' else None
            if sc['other_lines'] == 'family' and not scatter_lines:
                words.append("the scatter: other lines 'family' asked, but the scan gave none of the family's lines, "
                             "so those the scatter's built-in K and L lines lack are read as scatter")
            if sc['rate_blur']:
                law = _rate_law(sc, words)
                if law is not None and rates is None:
                    words.append('the rate blur: no rates given')
                    law = None
                if law is not None:
                    scatter = 'model_rate'
                else:
                    words.append('the rate blur left out: the scatter is held without it (rung 4)')
    if bg['source'] in ('scale', 'held') and not bg['terms']:
        words.append("the background: '%s' with no term has nothing to scale, so the sum and each element are fitted "
                     "with no background" % bg['source'])
    esc = float(escape_scale) if escape is not False else 1.0
    if p['escape']['scale'] == 'reed-ware' and esc != 1.0:
        words.append("the escape: Reed and Ware's fraction, as the preset asks, not the scan's own scale (%.3g x it)"
                     % esc)
        esc = 1.0
    width = ELEMENT_WIDTHS[s['width']]
    if width != 'detector' and s['fixed_fwhm_kev'] > 0:
        width = 'fixed'
    from_run = bool(p['width']['from_run'])
    fam_mode = p['family']['mode']
    noise_beam = None           # the run's noise and the family's lines need the beam where no scatter takes it
    needs = [w for w, on in (('the noise from the run', width == 'detector' and from_run),
                             ("the family's lines", fam_mode != 'none')) if on]
    if needs and scatter == 'none' and beam_kev is not None:
        try:
            b = np.asarray(beam_kev, float)
        except (TypeError, ValueError):
            b = np.array([np.nan])
        lost = {'the noise from the run': 'so the noise as set', "the family's lines": 'so none is fitted'}
        if not np.any(np.isfinite(b)):
            words += ["%s: the points' beam energies are not numbers, %s" % (w, lost[w]) for w in needs]
        elif float(np.nanmax(b)) > 200.0:
            words += ["%s: the points' beam energies run to %g, which looks like eV (keV wanted), %s"
                      % (w, float(np.nanmax(b)), lost[w]) for w in needs]
        else:
            noise_beam = beam_kev
    eo = ElementsOptions(line_options=fo, background=bg['source'], terms=tuple(bg['terms']), prior_kev=prior,
                         fwhm_bounds=tuple(li['fwhm_bounds_kev']), strip_escapes=escape,
                         escape_scale=esc, dt_factors=dt_factors, shifts_kev=shifts_kev, rates=rates, shape=shape, shape_free=free,
                         core=s['shape'],
                         scatter=scatter, beam_kev=beam_kev if scatter != 'none' else noise_beam,
                         edge_kev=edge_kev if scatter != 'none' else None, rate_law=law,
                         scatter_shapes=scatter_shapes if scatter != 'none' else None, scatter_lines=lines,
                         scatter_parts=parts, pull_share=float(li['pull_share']), width=width,
                         fixed_fwhm_kev=float(s['fixed_fwhm_kev']), noise_kev=float(s['noise_kev']),
                         noise_from_run=from_run and width == 'detector',   # read only there: built-ins as before
                         weights=st['weights'],                             # #739 step 6: both fits'
                         # #739 step 9's rows: the pull on the tail's length (#773), the line test with the
                         # Statistics part's fallback and limits (they act only with it on) and the fallback's core
                         shape_pull=shape_pull, shape_pull_target=li['pull_target'], line_test=st['line_test'],
                         fallback=bool(st['fallback']), limits=bool(st['limits']),
                         fallback_core=st['fallback_core'],
                         centre=li['centre'],                               # the Line's centre row (#739)
                         width_law=bool(p['width']['rate_law']))            # #739 width law C's switch
    for key, part in (('free_share', 'tail'), ('free_length', 'tail'), ('free_step', 'step')):
        if li[key] and not li[part]['on']:
            words.append("the line: %s asked, but the %s is off" % (key.replace('_', ' '), part))
    if tgt is not None:
        words += ['%s; fitted with it' % w for w in targets.checks(tgt, beam_kev, fo.x_range)]
    fam = None
    if fam_mode in ('edge', 'window'):
        fam = family
        if tgt is not None:
            if fam is not None and fam != tgt:
                words.append("the family's lines at the window's edge: the family given, %s, not Target's %s"
                             % (fam, tgt))
            fam = tgt if fam is None else fam
        if fam is None:
            from .fluorescence import guess_family
            b = None
            if beam_kev is not None:
                bb = np.asarray(beam_kev, float).ravel()
                bb = bb[np.isfinite(bb)]
                b = float(np.median(bb)) if len(bb) and np.median(bb) < 200.0 else None
            fam = guess_family(fo.centres[0] if fo.centres else None, b)
            # 'window' (every built-in's since #739 (c)) says nothing where none can be guessed here: the fit says
            # where it places none, and why (elements._family)
            if fam or fam_mode == 'edge':
                words.append("the family's lines at the window's edge: %s" % (
                    '%s, the family guessed from the line asked for' % fam if fam else
                    'no family given, and none could be guessed (it needs the line asked for and the beam energy in '
                    'keV), so none is fitted'))
    # #739 step 4: the series' other peaks too, where two or more peaks or centres are asked (0, as many as the sum
    # fit finds, keeps one line in the per-element fit, as before)
    several = s['n_peaks'] > 1 or len(fo.centres or ()) > 1
    eo = replace(eo, peaks='series' if several else 'line', family_lines=fam_mode if fam else 'none', family=fam,
                 family_ratios=p['family']['ratios'])
    # #739 (c), its second part: 'window' places the family in Fit lines' sum fit too (the engine's line test); 'edge'
    # leaves it to Fit lines' own rule there (#365, ``family``), as before
    sum_window = fam_mode == 'window' and bool(fam)
    extra = dict(poisson=st['weights'] == 'poisson', width_from_run=bool(p['width']['from_run']),
                 width_law=bool(p['width']['rate_law']),
                 fallback=bool(st['fallback']), limits_when_refused=bool(st['limits']), family=fam, target=tgt,
                 family_lines='window' if sum_window else 'none',
                 family_ratios=p['family']['ratios'] if sum_window else 'table')
    window = {path: copy.deepcopy(filed[path] if path in filed else _leaf(p, path)) for path in WINDOW_PATHS}
    return PresetOptions(sum_kw, eo.check(), words, dict(p['fit']), extra, window)


#: keV above the line asked for: a window whose top reaches past this takes in the scatter's sizing window
#: (``scatter.LINE_GAP``: it starts there, above the line's window) and, on a scan below its edge, the scatter peak
SLOW_TOP_KEV = scatter_model.LINE_GAP


def slow_warning(preset, line_options=None):
    """The words of the warning where ``preset`` on a window with ``line_options`` (``to_options``' first two
    arguments: the preset and the window's ``peaks.FitOptions``, its range and the line asked for; a pinned range or
    centres win, as there) can make the fit very slow, else None (LSS_Reader2 #810; the owner's ruling of 2026-12-22
    on 'wide': "A 52 minute fit might be acceptable for publication, but it would have to be worth it. Not a default
    and should carry a warning."). One sentence, for the Fit setup's warning, its tooltip and the run's log line.

    It is slow where the window's top is more than ``SLOW_TOP_KEV`` above the line (a window not given is the whole
    spectrum, so it is): on a scan below its edge the window then takes in the scatter peak, which the reader's gate
    holds no model of there (``mcaelements_fit.line_model``: only on scans crossing an edge). The points below the
    edge take the cheap model in a box of their own, clear of the scatter peak, and are never refitted (``elements``
    module docs, 8), but the fits made on the whole window find the peak in it: the series' fits on the sums (Fit
    lines' line test, the start and, where some points are above the edge, the shape on the sums) and each point's
    fit above the edge. Without a line asked for (no centres) it says nothing: the window's top cannot be placed
    against the line.

    Measured (card s123's same-load census, on the real 65 main-set energy scans, on main's code with #810's
    below-edge model and the tail law, 24 fits at once on one PC): #789's 'wide', tail-scatter (today the default
    preset; every built-in fits the family's lines, 'window' and free, since #739 (c)) with the box from the line
    -0.9 to +1.0 keV instead of the census's -0.53 to +0.425 keV, took a median 2.1 times tail-scatter's time per scan, 10 times at the 95th percentile, and 9 to 82 times on five
    short scans mostly or wholly below their edge (their beam 0.8 to 1.0 keV above the line, inside the box), 4.4 h
    against 2.0 h over the 65. A profile of the two slowest found the time in those fits: on the one wholly below,
    the line test and the start on the sums; on the one partly below, mostly the shape on the sums, then the
    points' fits. Before the below-edge model (card s120's census, 14 fits at once) the same box took 80 to 370
    times on those five, in the guard's refits. Only that one box was measured: the threshold is where the
    scatter's sizing window starts, from the cause above, not an edge found by trying boxes."""
    po = to_options(preset, line_options)
    fo = po.sum['options']
    if not fo.centres:
        return None
    if fo.x_range:
        top = max(float(v) for v in fo.x_range) - float(fo.centres[0])
        if not top > SLOW_TOP_KEV:
            return None
        where = "this window's top, %.2f keV above the line," % top
    else:
        where = 'this window, the whole spectrum,'
    return ("Slow: %s can take in the scatter peak, and a few short scans below their edge can then take up to "
            "about 80 times as long as with the default window: worth it only for a final, publication fit." % where)


def describe(preset):
    """The steps the preset runs, one sentence each, for a tooltip or a record."""
    p, _ = validate(preset)
    s, li, bg = p['sum'], p['line'], p['background']
    head = ['The model: %s; the main result: %s.' % (MODELS[p['fit']['model']], MAINS[p['fit']['main']])]
    out = ['The sum: %s peaks on a background of %s; the width %s; the Si escape: %s.' % (
        s['shape'], ', '.join(s['terms']) or 'no term', {'auto': 'chosen by the fit', 'detector': "the detector's",
                                                         'sum': "the sum's"}[s['width']], s['escape'])]
    on = [n for n in ('tail', 'step') if li[n]['on']]
    if p['fit']['model'] == 'fit-lines':
        return head + out
    if on:
        out.append('Each element: a Gaussian core with %s.' % ' and '.join(
            'the %s %s' % (n, 'held' if li[n]['held'] else 'free at each point') for n in on))
    else:
        out.append('Each element: a Gaussian.')
    ew = ELEMENT_WIDTHS[s['width']]
    if ew != 'detector' and s['fixed_fwhm_kev'] > 0:
        ew = 'fixed'
    if ew != 'pulled':                                # #739 step 3: the width's rows act on both fits
        out.append("Each element's width: %s, and the sum's at each point alike." % {
            'sum': "held at its own sum's fit", 'detector': "held at the detector's",
            'fixed': 'held at %g keV' % s['fixed_fwhm_kev']}[ew])
    src = {'own': 'its own', 'scale': "the sum's times a fitted scale", 'held': "the sum's times a held scale"}
    out.append('The background: %s, of %s.' % (src[bg['source']], ', '.join(bg['terms']) or 'no term'))
    sc = bg['scatter']
    if sc['on']:
        held = [q for q in SCATTER_PARTS if sc[q]]
        out.append('The scatter held under the line: %s%s; other lines: %s.' % (
            ' and '.join(held) or 'no part', ', blurred by the count-rate law' if sc['rate_blur'] else '',
            sc['other_lines']))
    return head + out


def compare(presets, spectra, total=None, **kw):
    """Fit the scan once per preset and compare them: ``compare.compare`` (that module's docs; LSS_Reader2 #636's
    compare view)."""
    from .compare import compare as _compare
    return _compare(presets, spectra, total, **kw)


def nested(a, b):
    """True where ``a``'s per-element model is ``b``'s with some of ``b``'s fitted parameters fixed at zero, so that a
    likelihood-ratio comparison of the two applies (LSS_Reader2 #636's compare view): the same model, and not rung 0's
    'fit-lines' (it has no per-element model; the main result does not matter), the same sum section (its
    shape, terms, half-width, fixed FWHM, peak search, fix_centres and escape reach the per-element fit), the same
    pulls and bounds, the same scatter where either holds one (with neither holding one, its other settings do not
    matter); with source 'own',
    ``b``'s background terms include ``a``'s (with 'scale' or 'held' they must be the same; either with no term is
    'own' with none, as it is fitted); and each shape component the same in both, or off in ``a`` and on and free in
    ``b``. A component held, or
    the scatter held, adds no fitted parameter, so a pair that differs there is not nested; nor are identical models
    (nothing to test). The held shapes are fitted with each model's own background, so the nesting is close, not
    exact. Where ``b`` frees a shape component that ``a`` leaves out, ``a`` sits on that component's bound of 0 (and a
    tail's length is not defined at a tail of 0), so the plain chi-squared reference of the likelihood ratio does not
    hold: a chi-bar-squared or a simulated reference does."""
    pa, pb = validate(a)[0], validate(b)[0]
    la, lb, ba, bb = pa['line'], pb['line'], pa['background'], pb['background']
    if pa['fit']['model'] != pb['fit']['model'] or pa['fit']['model'] == 'fit-lines':
        return False
    if any(pa[sec] != pb[sec] for sec in ('sum', 'family', 'window', 'peaks', 'width', 'statistics', 'escape')):
        return False      # what the series fit the per-element fit starts from, or its strip, takes
    if any(la[k] != lb[k] for k in ('pull_centre_ev', 'pull_fwhm_ev', 'fwhm_bounds_kev', 'free_share',
                                    'free_length', 'free_step')):
        return False
    sa, sb = ba['scatter'], bb['scatter']
    holds = [sc['on'] and any(sc[q] for q in SCATTER_PARTS) for sc in (sa, sb)]
    if any(holds) and sa != sb:
        return False
    src_a, src_b = (bx['source'] if bx['terms'] else 'own' for bx in (ba, bb))
    if src_a != src_b:
        return False
    if src_a == 'own':
        if not set(ba['terms']) <= set(bb['terms']):
            return False
        extra = len(set(bb['terms']) - set(ba['terms']))
    elif ba['terms'] != bb['terms']:
        return False
    else:
        extra = 0
    for n in ('tail', 'step'):
        if la[n] == lb[n]:
            continue
        if la[n]['on'] or not lb[n]['on'] or lb[n]['held']:
            return False
        extra += 1
    return extra > 0
