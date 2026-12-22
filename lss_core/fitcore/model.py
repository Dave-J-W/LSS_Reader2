"""The one entry of the MCA line fit (LSS_Reader2 #739, step 9a of the one engine): ``fit(data, preset, ...)`` for a
series of several elements, a one-element detector and a single spectrum, with the main result.

The owner, 2026-12-17, on #739: "every option should combine with every other, one engine". The engine is the
per-element fit (``fitcore.elements``), which since #739's steps 1 to 8 takes every option of Fit lines' fit too, and
since step 9b is Fit lines' fit itself (``fluorescence.fit_line_series`` runs the engine's rung 0). This module is its
one entry; the window still calls Fit lines and the per-element fit itself until gui man's pull request after 9a moves
it here (main man, 2026-12-18).

**The models** (the preset's ``fit.model``, ``presets.MODELS``). The default stays 'two-models', every built-in's, so
no number moves (main man's answer to Q2, 2026-12-18; the owner picks the default in main man's batch):

- **'two-models'**: the Sum is Fit lines' fit (``fluorescence.fit_line_series``, or the recommender's
  ``fit_line_series_recommended``) with the preset's sum section, which since step 9b is the engine's rung 0; each
  element and Combined are the engine's (``elements.fit_elements``) with its line and background sections.
- **'per-element'**, the one model: one engine run fits the sum at each point, each element and Combined, with the
  line and background sections. The Sum is that run's sum. (The value is the one the presets already had, so stored
  presets read as they are.)
- **'fit-lines'**, rung 0: the one model at rung 0's settings, taken from the sum section (``rung0_options``):
  Fit lines' fit through the engine, which equals Fit lines at every point to the bit where the line is solved
  linearly (``tests/test_line_test.py``). Here it fits each element too. It stays a model value until the centre held
  has a preset row (main man, 2026-12-18).

**The two halves.** ``fit_sum(data, po, ...)`` gives the Sum (under 'per-element' and 'fit-lines' the whole engine
run, the elements included); ``fit_rest(both, po, elements, data, ...)`` fits the elements under 'two-models' (nothing
more under the others) and names the main result. ``fit`` is the two. A window calls the halves, so that the sum is
drawn before the elements are fitted (the owner, 2026-12-10).

**The result** is ``fit_line_series``' dict, its keys and their meaning, so that a reader of Fit lines' result (the
reader's ``fitlines.outcome``) reads it unchanged: 'xeray', 'ref', 'each', 'j', 'step', 'options', 'width_at',
'refused', 'fallback', 'fallback_kind', 'escape', 'escape_mode', 'limits', 'escape_scale', 'width_err',
'edge_lines', 'delta_chi2', 'noise', and with the recommender its own keys ('method', 'tried', 'error_scale', ...).
From an engine run (``fluorescence.engine_result``, as Fit lines builds its own since step 9b): 'each' is the
engine's sum at each point (``ElementsFit.total``), the line first ('j' 0); 'ref' the series fit of the sum
(``ElementsFit.series_ref``), its line first; the line test's record gives 'options', 'width_at', 'fallback',
'fallback_kind', 'limits', 'width_err', 'edge_lines', 'delta_chi2', 'noise', 'fit_lines_refused' and 'notes', and
'refused' is '' (there is a number); XeRay runs beside it, its own code (the owner, CONSIDERED on #739, 2026-12-18).
It adds:

- 'model' (as asked) and 'main' (the scan's result: 'sum' or 'combined'), 'main_asked' (the preset's ``fit.main``):
  'combined' is the main result only where two elements or more were fitted, else the sum's, and 'words' says so.
  Both results are always there; which one a reader writes as the scan's is 'main';
- 'elements': the engine's ``ElementsFit`` (None where no engine ran: 'two-models' with no elements given);
- 'words': ``presets.to_options``' words and this module's.

**The recommender** (``recommend``, the preset row ``statistics.recommend``; off by default). Under 'two-models' it is
``fit_line_series_recommended``, as the window runs it; the elements keep the preset's. Under 'per-element' and
'fit-lines' it is the same recommender with the engine as its runner (``fluorescence.fit_line_series_recommended``'s
``runner``): each bench method's options (the weights, the width from the sum or the detector, the escape stripped
or not, the check: line test 'on', or 'nocheck' for a plain method) replace those of the engine run, the sum's and
the elements' alike, and the rest of the preset is kept, but for the fallback: the recommender turns it on, as Fit
lines' recommender does (#809, main man, 2026-12-18: the bench scored its methods with the fallback on, so the rule
table's errors hold only with it). Where the preset has Fallback off, the engine's notes and the Sum's 'notes' say
so (``RECOMMENDER_FALLBACK``). Its error scale multiplies the Sum's errors only, as in Fit lines (#799 item 6, ported
as it is: ``fluorescence._scale_errors``, called there). A tried method runs the whole engine; the result is the
accepted run's.

**on_xeray, on_fit, on_point** (for LSS_Reader2 #743's live rows; they show progress only, the result does not
depend on them): ``on_xeray(k, XeRayFit)`` with spectrum k's XeRay fit as soon as it is made, the very object the
result's 'xeray' holds (as ``fit_line_series``' own: Fit lines' window draws it until the Sum's fit replaces it),
``on_fit(k, FitResult)`` with the Sum's fit at point k (Fit lines' own under 'two-models'; the engine's sum under the
others), ``on_point(k, PointFit)`` with the engine's point k (``elements.fit_elements``). With the recommender on
(LSS_Reader2 #743, the owner's ruling (d) of 2026-12-20: the recommended fit drawn live, then redrawn once),
``on_method(method)`` is called as each fit tried starts and ``on_fit`` with each of its points' Sum fits as it is
made (``fluorescence.fit_line_series_recommended``' hooks), so that a window clears what the last try drew; its tried
fits are not the result, so ``on_xeray`` and ``on_point`` are not called then, and nothing is called at the end.
"""
from dataclasses import replace

import numpy as np

from . import elements as E
from . import fluorescence as fl
from . import presets as P

MODELS = P.MODELS
MAINS = P.MAINS
RECOMMENDER_FALLBACK = 'the recommender turns the fallback on'     # #809: over a preset's Fallback off (module docs)


def options_of(preset=None, line_options=None, **scan):
    """``presets.to_options`` for ``preset`` (a preset dict, a built-in's id, or None: built-in ``presets.DEFAULT``)
    on a scan (``scan``: ``to_options``' keywords)."""
    if preset is None or isinstance(preset, str):
        preset = P.built_in(preset or P.DEFAULT)
    return P.to_options(preset, line_options, **scan)


def rung0_options(po, n_spectra, beam_kev=None, noise_set=None, escape_scale=1.0, method=None):
    """Rung 0's engine options: Fit lines' fit as the one engine runs it (the settings of #739 step 7's and 8's gate),
    from the preset's options ``po`` (``presets.to_options``: its sum section and extras): the line test on, the centre
    held at the series', the width the sum's (the detector's where the sum section asks it, or 'auto' on one spectrum,
    as Fit lines, #334), the series' peaks, the sum's core with no tail, step or scatter, its background terms, its
    escape, weights, fallback and limits, the noise from the run where asked. ``method``: a bench method's options
    (``fluorescence.reader_method``: poisson, detector_width, strip_escapes, credible), which replace the preset's."""
    s, x = po.sum, po.extra
    poisson, dw, strip, credible = x['poisson'], s['detector_width'], s['strip_escapes'], True
    if method is not None:
        poisson, dw, strip, credible = (method['poisson'], method['detector_width'], method['strip_escapes'],
                                        method['credible'])
    return E.fit_lines_options(s['options'], poisson=poisson, detector_width=dw, noise_kev=s['noise_kev'],
                               strip_escapes=strip, credible=credible, limits_when_refused=x['limits_when_refused'],
                               fallback=x['fallback'], noise_set=noise_set, family=x['family'], beam_kev=beam_kev,
                               width_from_run=x['width_from_run'], escape_scale=escape_scale,
                               target=x.get('target'), n_spectra=n_spectra,
                               family_lines=x.get('family_lines', 'none'),           # #739 (c): the family's
                               family_ratios=x.get('family_ratios', 'table'),        # groups in the Sum
                               width_law=bool(s.get('width_law', x.get('width_law', True))))   # #739's switch


def _xeray(data, fo, on_xeray=None):
    x = np.asarray(data[0], float)[:, 0]
    centre = fo.centres[0] if fo.centres else None
    xr = []
    for k, d in enumerate(data):
        xr.append(fl.xeray_fit(x, np.asarray(d, float)[:, 1], np.asarray(d, float)[:, 2], fo.x_range, centre))
        if on_xeray is not None:
            on_xeray(k, xr[-1])
    return xr


def _sum_of(fe, data, eo, xr):
    """The Sum of an engine run ``fe`` (an ``ElementsFit``) as ``fit_line_series``' dict (module docs)."""
    x = np.asarray(data[0], float)[:, 0]
    return fl.engine_result(fe, xr, float(np.median(np.abs(np.diff(x)))), eo.strip_escapes, eo.escape_scale)


def _engine_options(po, model, n_spectra, elements_options, beam_kev, noise_set, escape_scale):
    if model == 'fit-lines':
        return rung0_options(po, n_spectra, beam_kev, noise_set, escape_scale)
    return (elements_options if elements_options is not None else po.elements).check()


def _runner(base, spectra, xr):
    """The recommender's runner on the engine (module docs): each method's options replace ``base``'s, and the
    fallback is on (``RECOMMENDER_FALLBACK``, a note where ``base`` has it off)."""
    def run(data, options, noise_kev=fl.NOISE_KEV_DEFAULT, progress=None, noise_set=None, beam_kev=None,
            measured_noise=None, escape_scale=1.0, poisson=True, detector_width=False, strip_escapes=True,
            credible=True, on_fit=None, **_):
        dw = (len(data) == 1) if detector_width is None else bool(detector_width)
        eo = replace(base, line_options=options, weights='poisson' if poisson else 'data',
                     width='detector' if dw else 'sum', strip_escapes=strip_escapes,
                     escape_scale=float(escape_scale) if strip_escapes is not False else 1.0,
                     line_test='on' if credible else 'nocheck', noise_kev=float(noise_kev), noise_set=noise_set,
                     beam_kev=base.beam_kev if base.beam_kev is not None else beam_kev, fallback=True).check()
        point = None if on_fit is None else (lambda k, pf: on_fit(k, pf.total))     # the live hook (module docs)
        fe = E.fit_elements(spectra, list(data), eo, progress=progress, on_point=point)
        if not base.fallback:                   # the preset's Fallback off, overridden (#809)
            fe.notes = '; '.join(n for n in (fe.notes, RECOMMENDER_FALLBACK) if n)
        both = _sum_of(fe, data, eo, xr)
        if not base.fallback:
            both['notes'] = list(both.get('notes') or []) + [RECOMMENDER_FALLBACK]
        both['elements'] = fe
        return both
    return run


def fit_sum(data, po, *, elements=None, elements_options=None, beam_kev=None, noise_set=None, escape_scale=1.0,
            recommend=False, experiment_type=None, angle_deg=90.0, progress=None, on_fit=None, on_point=None,
            on_xeray=None, on_method=None):
    """The first half (module docs): the Sum of the series ``data`` ([(N, 3)] energy keV / value / sigma per point; a
    single spectrum is a series of one) under ``po`` (``options_of`` / ``presets.to_options``). ``elements``: per
    element its series (as ``elements.fit_elements`` takes them), or None (a one-element detector or a single spectrum:
    the sum alone); ``elements_options``: the engine's options where the caller made them (the reader's gate on the
    held scatter), else ``po.elements``; ``beam_kev``: each point's beam energy or the run's (keV); ``noise_set``: the
    detector's noise is the user's (None: a noise other than 0.12 keV counts as set); ``escape_scale``: the scan's own
    factor on Reed's fraction (#548). ``on_xeray``, ``on_fit``, ``on_point``, ``on_method``: the live hooks (module
    docs). Returns the result dict, 'main' not yet named (``fit_rest``)."""
    data = [np.asarray(d, float) for d in data]
    model = po.fit.get('model', 'two-models')
    words = list(po.words)
    fo = po.sum['options']
    run_beam = E._run_beam(beam_kev)
    if model == 'two-models':
        kw = dict(noise_kev=float(po.sum['noise_kev']), noise_set=noise_set, beam_kev=run_beam,
                  poisson=bool(po.extra['poisson']), detector_width=po.sum['detector_width'],
                  strip_escapes=po.sum['strip_escapes'], escape_scale=float(escape_scale))
        if recommend:
            both = fl.fit_line_series_recommended(data, fo, experiment_type=experiment_type, angle_deg=angle_deg,
                                                  progress=progress, target=po.extra.get('target'), on_fit=on_fit,
                                                  on_method=on_method, **kw)
        else:
            both = fl.fit_line_series(data, fo, width_from_run=bool(po.extra['width_from_run']),
                                      fallback=bool(po.extra['fallback']),
                                      limits_when_refused=bool(po.extra['limits_when_refused']),
                                      family=po.extra.get('family'), target=po.extra.get('target'),
                                      family_lines=po.extra.get('family_lines', 'none'),
                                      family_ratios=po.extra.get('family_ratios', 'table'),
                                      progress=progress, on_fit=on_fit, on_xeray=on_xeray,
                                      rates=po.sum.get('rates'), n_elements=po.sum.get('n_elements'),
                                      width_law=bool(po.sum.get('width_law', True)), **kw)
        both = dict(both, elements=None)
    else:
        spectra = list(elements) if elements is not None else []
        eo = _engine_options(po, model, len(data), elements_options, beam_kev, noise_set, escape_scale)
        xr = _xeray(data, fo, None if recommend else on_xeray)
        if recommend:
            noise_kev = float(eo.noise_kev)
            both = fl.fit_line_series_recommended(
                data, eo.line_options or fo, poisson=eo.weights == 'poisson', detector_width=eo.width == 'detector',
                noise_kev=noise_kev, strip_escapes=eo.strip_escapes, credible=eo.line_test != 'nocheck',
                beam_kev=run_beam, experiment_type=experiment_type, angle_deg=angle_deg,
                noise_set=bool(noise_set) if noise_set is not None else abs(noise_kev - fl.NOISE_KEV_DEFAULT) > 1e-12,
                progress=progress, escape_scale=float(escape_scale), target=po.extra.get('target'),
                runner=_runner(eo, spectra, xr), on_fit=on_fit, on_method=on_method)
            if both.get('elements') is None:            # the recommender's own failure path ran no engine
                both = dict(both, elements=None)
        else:
            def point(k, pf):
                if on_fit is not None:
                    on_fit(k, pf.total)
                if on_point is not None:
                    on_point(k, pf)
            fe = E.fit_elements(spectra, data, eo, progress=progress,
                                on_point=point if (on_fit is not None or on_point is not None) else None)
            both = dict(_sum_of(fe, data, eo, xr), elements=fe)
    both.update(model=model, main_asked=po.fit.get('main', 'sum'), words=words)
    return both


def fit_rest(both, po, elements=None, data=None, *, elements_options=None, progress=None, on_point=None):
    """The second half (module docs): under 'two-models', the engine on ``elements`` and the sum ``data`` (``po``'s
    elements, or ``elements_options``), where elements are given; then the main result named ('main', and a word where
    'combined' was asked but fewer than two elements were fitted). ``both``: ``fit_sum``'s result, completed and
    returned."""
    if both.get('model', 'two-models') == 'two-models' and elements is not None and both.get('elements') is None:
        eo = (elements_options if elements_options is not None else po.elements).check()
        both['elements'] = E.fit_elements(list(elements), [np.asarray(d, float) for d in data], eo, progress=progress,
                                          on_point=on_point)
    fe = both.get('elements')
    n_el = len(fe.each) if fe is not None else 0
    asked = both.get('main_asked', 'sum')
    both['main'] = 'combined' if asked == 'combined' and n_el >= 2 else 'sum'
    if asked == 'combined' and n_el < 2:
        both['words'] = list(both.get('words') or []) + [
            "the main result: Combined asked, but %s, so the sum's fit is the scan's" % (
                'no element was fitted' if n_el == 0 else 'only one element was fitted')]
    return both


def fit(data, preset=None, *, elements=None, line_options=None, beam_kev=None, edge_kev=None, rates=None,
        scatter_lines=None, dt_factors=None, shifts_kev=None, scatter_shapes=None, escape_scale=1.0, family=None,
        file_facts=None, elements_options=None, noise_set=None, recommend=None, experiment_type=None,
        angle_deg=90.0, progress=None, on_fit=None, on_point=None, on_xeray=None, on_method=None):
    """The one entry (module docs): ``fit_sum`` then ``fit_rest`` for the series ``data`` under ``preset`` (a dict, a
    built-in's id, or None: ``presets.DEFAULT``), with the scan's inputs as ``presets.to_options`` takes them
    (``line_options``: the line's centres and range; ``beam_kev`` each point's beam energy, keV; ``edge_kev``,
    ``rates``, ``scatter_lines``, ``dt_factors``, ``shifts_kev``, ``scatter_shapes``, ``escape_scale``, ``family``,
    ``file_facts``). ``recommend``: None takes the preset's ``statistics.recommend``. ``on_xeray``, ``on_fit``,
    ``on_point``, ``on_method``: the live hooks (module docs). Returns the result dict."""
    po = options_of(preset, line_options, beam_kev=beam_kev, edge_kev=edge_kev, rates=rates,
                    scatter_lines=scatter_lines, dt_factors=dt_factors, shifts_kev=shifts_kev,
                    scatter_shapes=scatter_shapes, escape_scale=escape_scale, family=family, file_facts=file_facts)
    if recommend is None:
        recommend = bool(P.validate(preset if isinstance(preset, dict) else P.built_in(preset or P.DEFAULT))[0]
                         ['statistics'].get('recommend', False))
    both = fit_sum(data, po, elements=elements, elements_options=elements_options, beam_kev=beam_kev,
                   noise_set=noise_set, escape_scale=escape_scale, recommend=recommend,
                   experiment_type=experiment_type, angle_deg=angle_deg, progress=progress,
                   on_fit=on_fit, on_point=None if recommend else on_point,
                   on_xeray=None if recommend else on_xeray, on_method=on_method if recommend else None)
    return fit_rest(both, po, elements, data, elements_options=elements_options, progress=progress,
                    on_point=None if recommend else on_point)
