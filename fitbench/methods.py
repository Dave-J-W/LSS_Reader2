"""Every method the XRF runs used, as an engine plus its choices (fitbench.choices).

A method's ``id`` is the exact string the run files use: the shootout's methods
(tests/tools/xrf_shootout.py: READER, SINGLE_OPTIONS, OTHERS) and the tuning's variants, fairness probes and
series-step methods (tests/tools/xrf_tune.py: VARIANTS, PROBES, PROBES2, SERIES). A tuned id is
``library:key=value/...``; the helpers below read its settings the way xrf_tune.parse does and turn them into
choices, params and a plain label. Where the plan's mapping table and the code differ, the code was followed and
the method's note says so."""
from fitbench.registry import Method

CHOICE_IDS = ('window', 'background', 'lines', 'shape', 'width', 'calibration', 'escape', 'statistics', 'series',
              'error', 'refusal')


def _choices(**kw):
    """A full choices dict: every choice id, from keyword arguments (all must be given)."""
    assert set(kw) == set(CHOICE_IDS), sorted(set(CHOICE_IDS) ^ set(kw))
    return {c: kw[c] for c in CHOICE_IDS}


def _settings(method_id):
    """The ``key=value`` settings of a tuned id (as xrf_tune.parse)."""
    _, _, rest = method_id.partition(':')
    return dict(kv.split('=') for kv in rest.split('/') if kv)


def _method(id_, engine, label, choices, params=None, note=''):
    return Method(id_, engine, label, choices, dict(params or {}), note)


# ---- the reader -------------------------------------------------------------------------------------------

_READER_FIT = dict(window='box', background='polynomial', lines='main', shape='gaussian', width='free',
                   calibration='free_centre', escape='ignore', statistics='poisson', series='from_sum', error='fit',
                   refusal='refuse')
_READER_PARAMS = {'half_width_fwhm': 2, 'polynomial_order': 2}
_READER_NOTE = ('A Gaussian on a quadratic over the main line ± 2 FWHM; centre and width from the fit of the '
                'series\' sum, then each spectrum (lss_core.peaks.fit_series). No result when the sum cannot be '
                'fitted.')

# (id, label, changes from P1)
_READER_FITS = (
    ('fit_data', "The reader's line fit with data weights, the default until 2026-11-24",
     dict(statistics='data_weights')),
    ('p1', "The reader's line fit by Poisson likelihood, the default from 2026-11-24 to 2026-11-26", {}),
    ('p1p2', "The reader's Poisson fit, width fixed at the detector's resolution",
     dict(width='fixed_resolution')),
    ('p1p3', "The reader's Poisson fit, Si escape peaks stripped, the default since 2026-11-26", dict(escape='strip')),
    ('p1p2p3', "The reader's Poisson fit, width fixed at the detector's resolution and escape peaks stripped",
     dict(width='fixed_resolution', escape='strip')),
)


def _reader_methods():
    out = [_method('window', 'reader', 'Sum over the box of the main line ± 2 FWHM, no fit',
                   _choices(window='box', background='none', lines='main', shape=None, width=None, calibration=None,
                            escape='ignore', statistics=None, series='each', error='sqrt_counts', refusal='never'),
                   {'half_width_fwhm': 2},
                   'Sum All (lss_core.fluorescence.window_sum): the counts in the box, each spectrum alone, the '
                   'error from the counts\' own errors added in quadrature.')]
    for id_, label, change in _READER_FITS:
        out.append(_method(id_, 'reader', label, _choices(**dict(_READER_FIT, **change)), _READER_PARAMS,
                           _READER_NOTE))
    for id_, label, change in _READER_FITS:
        if id_ == 'fit_data':
            continue
        if id_ == 'p1p3':
            label = ("The reader's Poisson fit, Si escape peaks stripped, as the reader's Fit lines does since "
                     "2026-11-29, with the detector's noise as the noise setting")
        else:
            label = (label.split(', the default')[0] + ', with the check of the sum\'s line, with the detector\'s '
                     'noise as the noise setting')
        out.append(_method(id_ + '+credible', 'reader', label,
                           _choices(**dict(_READER_FIT, **dict(change, refusal='refuse_not_credible'))),
                           _READER_PARAMS, _READER_NOTE + _CREDIBLE_NOTE))
    return out


_CREDIBLE_NOTE = (' Then the check the app\'s fit makes since 2026-11-29 (lss_core.fluorescence.credible_line, #260): '
                  'when the line found in the sum is narrower than 0.5 or wider than 2.5 × the detector\'s width at '
                  'the line, or its centre is more than half that width from the line, the whole series gets no '
                  'number. The detector\'s width there comes from a noise setting: fitbench passes the detector\'s '
                  'noise (0.061 keV on blank E10-k), the app its noise preference (default 0.12 keV), so the two '
                  'refuse the same series only at the same noise setting. Where escape peaks are stripped, the app '
                  'strips them with the default escape scale, fitbench with the detector\'s.')


_READER_BY_ID = {m.id: m for m in _reader_methods()}


def _reader_each(id_):
    """``readereach:m=X``: the reader's method X with each spectrum a series of one (fairness probe)."""
    base = _READER_BY_ID[_settings(id_)['m']]
    label = base.label.split(', the default')[0]     # the probe is not the default, whatever its base is
    return _method(id_, 'reader', label + ', each spectrum alone',
                   dict(base.choices, series='each'), base.params,
                   'Fairness probe: the reader\'s fit with each spectrum alone, as XeRay, PyMca and Larch fit, '
                   'instead of the centre and width from the series\' sum.')


# ---- XeRay ------------------------------------------------------------------------------------------------

_XERAY_NOTE = ('A Gaussian on a straight line over the box, least squares with XeRay\'s bounds (centre within '
               '0.2 keV of the line), area A·σ·√(2π).')


def _xeray(id_, win='2', wt='0', series='0'):
    """XeRay's fit; the tuned ids (xrf_tune.xeray_t) set the box's half width ``win`` in FWHM, ``wt`` 1 for a
    refit with weights from the first fit's curve, ``series`` 1 for the series step."""
    plain = ':' not in id_
    note = _XERAY_NOTE
    if series == '1':
        label = 'XeRay, centre and width from the series\' sum, box of ± %s FWHM' % win
        statistics, how = 'unweighted', 'from_sum'
        note += (' Series step (xrf_tune.xeray_series): XeRay\'s fit of the sum fixes the centre and width; each '
                 'spectrum is then the Gaussian\'s height and the straight line, unweighted, with XeRay\'s bounds. '
                 'Error from that fit\'s covariance scaled by its misfit.')
    else:
        label = 'XeRay, box of ± %s FWHM, %s' % (win, 'refitted with weights from the model' if wt == '1' else 'unweighted')
        statistics, how = ('model_weights' if wt == '1' else 'unweighted'), 'each'
        if wt == '1':
            note += (' Refitted with weights 1/√(first fit\'s curve): least squares with Poisson weights from the '
                     'model, not a Poisson likelihood.')
    if plain:
        label = 'XeRay as published, unweighted, error from the counts in the box'
        note += ' Each spectrum alone; error √(all counts in the box), as XeRay reports it.'
    elif series != '1':
        note += ' Each spectrum alone; error from the fit\'s covariance (scaled by the misfit when unweighted).'
    return _method(id_, 'xeray', label,
                   _choices(window='box', background='polynomial', lines='main', shape='gaussian', width='free',
                            calibration='free_centre', escape='ignore', statistics=statistics, series=how,
                            error='sqrt_counts' if plain else 'fit', refusal='never'),
                   {'half_width_fwhm': float(win), 'polynomial_order': 1}, note)


# ---- PyMca ------------------------------------------------------------------------------------------------

_PYMCA_CONTINUUM = {2: 'linear', 3: 'parabolic', 4: 'linear polynomial'}
_PYMCA_NOTE = ('PyMca\'s ClassMcaTheory: every line of every element present at PyMca\'s ratios, Rayleigh and '
               'Compton peaks, Si escape peaks, statistical weights; zero and gain refined.')


def _pymca(id_, tails='0', bg='s30', width='fixed', range='full', series='0', cont='fixed', label=None):
    """PyMca; the tuned ids (xrf_tune.pymca_t) set ``tails``, ``bg`` (sN a SNIP strip of N channels, cN no strip
    and PyMca's continuum N), ``width`` 'free' (noise and Fano refined), ``range`` 'narrow' (the target's lines
    ± 1 keV), ``series`` 1 (the series step) and ``cont`` (the continuum fixed or fitted in that step)."""
    params, words = {}, []
    note = _PYMCA_NOTE
    if bg.startswith('s'):
        background = 'snip'
        params['snip_channels'] = int(bg[1:])
        words.append('SNIP %s channels' % bg[1:])
    else:
        background = 'polynomial'
        n = int(bg[1:])
        params['continuum'] = n
        words.append('%s continuum' % _PYMCA_CONTINUUM[n])
        if n == 4:
            params['polynomial_order'] = 5
            note += ' Continuum 4 is PyMca\'s linear polynomial, of order 5 (linpolorder).'
    shape = 'tails' if tails == '1' else 'gaussian'
    words.insert(0, 'peaks with tails' if tails == '1' else 'Gaussian peaks')
    if width == 'free':
        words.append("detector's noise and Fano factor refined")
    if range == 'narrow':
        words.append("the target's lines ± 1 keV only")
    statistics, how = 'data_weights', 'each'
    if series == '1':
        statistics, how = 'model_weights', 'from_sum'
        if cont == 'free':
            background = 'free_continuum'
        words.append('shapes from the series\' sum, continuum %s' % ('fitted' if cont == 'free' else 'fixed'))
        note += (' Series step (xrf_tune.pymca_series): PyMca\'s full fit of the sum gives every component\'s curve '
                 'and the continuum; each spectrum is then the components\' amplitudes by least squares with '
                 'Poisson weights from the sum\'s model scaled to that spectrum (two passes): weights from the '
                 'model, not a Poisson likelihood. The continuum is the sum\'s, scaled by the spectrum\'s share of '
                 'the counts, held fixed (cont=fixed) or with its amplitude fitted (cont=free). Error from that '
                 'step\'s covariance.')
    else:
        note += ' Each spectrum alone; error PyMca\'s own.'
    if label is None:
        label = 'PyMca, ' + ', '.join(words)
    return _method(id_, 'pymca', label,
                   _choices(window='lines_1kev' if range == 'narrow' else 'full', background=background,
                            lines='all_elements', shape=shape,
                            width='free' if width == 'free' else 'fixed_resolution', calibration='refined',
                            escape='model', statistics=statistics, series=how, error='fit', refusal='never'),
                   params, note)


# ---- PyXRF ------------------------------------------------------------------------------------------------

_PYXRF_NOTE = ('scikit-beam\'s xrf_model as PyXRF fits a map: a nonlinear fit of the series\' sum (fit_with_tail: '
               'Compton width, tail and angle free; calibration and detector width fixed; SNIP background), then '
               'each spectrum by weighted non-negative least squares with that model.')


def _pyxrf(id_, bgw='0.5', wt='data', range='full'):
    """PyXRF; the tuned ids (xrf_tune.pyxrf_t) set the SNIP width ``bgw`` (its background_width), ``wt`` 'model'
    for weights from the first fit's curve, ``range`` 'narrow' (the target's lines ± 1 keV)."""
    plain = ':' not in id_
    note = _PYXRF_NOTE
    if plain:
        label = 'PyXRF as configured by default, SNIP width 0.5, no error reported'
        note += ' No errors are reported (error none).'
    else:
        words = ['SNIP width %s' % bgw, 'weights from the model' if wt == 'model' else 'weights from the data']
        if range == 'narrow':
            words.append("the target's lines ± 1 keV only")
        label = 'PyXRF, ' + ', '.join(words)
        note += (' The SNIP background is taken off each spectrum too; error from the weighted linear step\'s '
                 'covariance.')
        if wt == 'model':
            note += (' Refitted with weights 1/(first fit\'s curve): least squares with Poisson weights from the '
                     'model, not a Poisson likelihood.')
    return _method(id_, 'pyxrf', label,
                   _choices(window='lines_1kev' if range == 'narrow' else 'full', background='snip',
                            lines='all_elements', shape='tails', width='fixed_resolution', calibration='fixed',
                            escape='ignore', statistics='model_weights' if wt == 'model' else 'data_weights',
                            series='from_sum', error='none' if plain else 'fit', refusal='never'),
                   {'background_width': float(bgw)}, note)


# ---- Larch ------------------------------------------------------------------------------------------------

_LARCH_NOTE = ('larch.xrf.xrf_model with the beam in keV and the elements\' amplitudes started from the data: '
               'Hypermet peaks, Si escape, calibration and detector width fixed.')


def _larch(id_, scatter='full', each='0', bg='0', error='fit', label=None):
    """Larch; the tuned ids (xrf_tune.larch_t) set ``scatter`` ('full': elastic and Compton peaks; 'c2': and a
    second Compton peak; 'narrow': the target's lines ± 1 keV, Larch's background, no excitation scatter peaks),
    ``each`` 1 (each spectrum alone, else the series' sum then each spectrum) and ``bg`` 1 (Larch's background
    in the full model too)."""
    params, words = {}, []
    note = _LARCH_NOTE
    if scatter == 'narrow':
        words.append("the target's lines ± 1 keV, no excitation scatter peaks")
    elif scatter == 'c2':
        params['compton_peaks'] = 2
        words.append('a second Compton peak')
    else:
        words.append('elastic and Compton peaks')
    continuum = scatter == 'narrow' or bg == '1'
    if bg == '1':
        words.append("Larch's own background")
    words.append('each spectrum alone' if each == '1' else "the series' sum then each spectrum")
    if continuum:
        note += ' Larch\'s xrf_background is added as a component with its amplitude fitted.'
    else:
        note += ' No continuum: the model drops to zero past its last line.'
    if each == '1':
        note += ' Each spectrum fitted alone; error Larch\'s standard error.'
    else:
        note += (' The sum fitted, then each spectrum by least squares on the fitted components, weighted by '
                 '1/√counts.')
        note += (' No errors are reported.' if error == 'none'
                 else ' Error from that linear step\'s covariance.')
    if label is None:
        label = 'Larch, ' + ', '.join(words)
    return _method(id_, 'larch', label,
                   _choices(window='lines_1kev' if scatter == 'narrow' else 'full',
                            background='free_continuum' if continuum else 'none', lines='all_elements',
                            shape='tails', width='fixed_resolution', calibration='fixed', escape='model',
                            statistics='data_weights', series='each' if each == '1' else 'from_sum', error=error,
                            refusal='never'),
                   params, note)


# ---- phase 4's engines: the template fit, Sherpa, the Bayesian fit ------------------------------------------

_SETTING_WORDS = {('exp', '10'): 'a ten times longer blank', ('smooth', '5'): 'the blank smoothed over 5 channels',
                  ('terr', '1'): "the blank's counting noise added to the error (to first order: about 0.73 x "
                                 "its real size on a sparse box at one exposure)",
                  ('prior', 'jeffreys'): "Jeffreys' prior on the area"}


def _template(id_, win='2', series='1', exp='1', smooth='0', terr='0'):
    """The template fit (tests/tools/xrf_template.template_t): ``win`` the box's half width in FWHM, ``series`` 1
    for the series step, and three settings that are not choices: ``exp`` the blank's exposure as a multiple of
    the data's (on both benches; on the real blanks only where the other blank holds the counts), ``smooth`` a moving average of that many channels, ``terr`` 1 the blank's noise in
    the error."""
    words = ["the series' sum then each spectrum" if series == '1' else 'each spectrum alone']
    for k, v, d in (('exp', exp, '1'), ('smooth', smooth, '0'), ('terr', terr, '0')):
        if v != d:
            words.append(_SETTING_WORDS.get((k, v), '%s %s' % (k, v)))
    note = ('A scale times a blank measured apart from the data, with the data\'s exposure (on the synthetic '
            'bench an independent draw of the excitation scatter, one per replicate series; on the real blanks '
            'another blank of the same beam energy, thinned to the data\'s exposure) plus a Gaussian, by Poisson '
            'likelihood over the main line ± %s FWHM; the error from the curvature of the likelihood. No number '
            'where there is no other blank.' % win)
    return _method(id_, 'template', 'Template fit, box of ± %s FWHM, %s' % (win, ', '.join(words)),
                   _choices(window='box', background='template', lines='main', shape='gaussian', width='free',
                            calibration='free_centre', escape='ignore', statistics='poisson',
                            series='from_sum' if series == '1' else 'each', error='fit', refusal='refuse'),
                   {'half_width_fwhm': float(win), 'blank_exposure': float(exp), 'smooth_channels': int(smooth),
                    'template_error': terr == '1'}, note)


def _sherpa(id_, stat='cash', bkg='poly', win='2', series='1'):
    """Sherpa (tests/tools/xrf_sherpa.sherpa_t): ``stat`` cash or wstat (W needs ``bkg=template``), ``bkg`` poly
    (a quadratic) or template (the measured blank), ``win`` and ``series`` as the others."""
    words = ['Cash statistic' if stat == 'cash' else 'W statistic',
             'on a quadratic' if bkg == 'poly' else 'on the measured blank',
             "the series' sum then each spectrum" if series == '1' else 'each spectrum alone']
    note = ("Sherpa's NormGauss1D over the main line ± %s FWHM, Nelder-Mead; the error from conf (1-sigma profile "
            'likelihood). Run in its own environment.' % win)
    return _method(id_, 'sherpa', 'Sherpa, ' + ', '.join(words),
                   _choices(window='box', background='polynomial' if bkg == 'poly' else 'template', lines='main',
                            shape='gaussian', width='free', calibration='free_centre', escape='ignore',
                            statistics='poisson' if stat == 'cash' else 'wstat',
                            series='from_sum' if series == '1' else 'each', error='profile', refusal='refuse'),
                   {'half_width_fwhm': float(win), 'polynomial_order': 2} if bkg == 'poly'
                   else {'half_width_fwhm': float(win)}, note)


def _bayes(id_, win='2', series='1', prior='flat', width='sum', esc='1'):
    """The Bayesian fit (tests/tools/xrf_bayes.bayes_t): ``width`` sum (from the fit) or detector (fixed at the
    stated resolution), ``esc`` 1 the Si escape a fixed term of the model, ``prior`` flat or jeffreys (a setting,
    not a choice)."""
    words = ["the series' sum then each spectrum" if series == '1' else 'each spectrum alone']
    if width == 'detector':
        words.append("width fixed at the detector's")
    words.append('Si escape in the model' if esc == '1' else 'Si escape ignored')
    if prior != 'flat':
        words.append(_SETTING_WORDS.get(('prior', prior), 'prior ' + prior))
    note = ('A Gaussian on a quadratic over the main line ± %s FWHM; the posterior of the line\'s photons and the '
            'background terms under the Poisson likelihood, by a random-walk Metropolis chain; the posterior '
            'median and half the central 68 %% interval. No number from a chain with fewer than 200 effective '
            'samples.' % win)
    return _method(id_, 'bayes', 'Bayesian fit, box of ± %s FWHM, %s' % (win, ', '.join(words)),
                   _choices(window='box', background='polynomial', lines='main', shape='gaussian',
                            width='fixed_resolution' if width == 'detector' else 'free', calibration='free_centre',
                            escape='model' if esc == '1' else 'ignore', statistics='poisson',
                            series='from_sum' if series == '1' else 'each', error='posterior', refusal='refuse'),
                   {'half_width_fwhm': float(win), 'polynomial_order': 2, 'prior': prior}, note)


# ---- phase 6: the hybrid recommender ------------------------------------------------------------------------

_RECOMMENDER_TYPES = {'time_series': 'a time series (burn test)', 'single_spectrum': 'a single spectrum',
                      'xfntr': 'an XFNTR curve', 'detection_limit': 'the detection limit'}


def _recommender(id_, type='time_series', reader='0'):
    """The hybrid recommender (tests/tools/xrf_recommend.recommend_t) for one experiment type: it chooses the method
    per call, from the conditions it recognises, so its id makes no choice (every choice None). ``reader='1'``: the
    reader's option, the reader's own code path (xrf_recommend.reader_option)."""
    if reader == '1':
        note = ("The reader's option: lss_core.fluorescence.fit_line_series_recommended itself, as the reader's Fit "
                "lines runs it with the preference on: only the reader's own fits, through the reader's copy of the "
                "rule table, no neighbours stated, the detector's noise as set, and the reader's default (p1p3 with "
                "the line check) as the last resort. Its calls are logged with the recommender's (reader 1).")
        return _method(id_, 'recommender', "The reader's option, for %s" % _RECOMMENDER_TYPES[type],
                       dict.fromkeys(CHOICE_IDS), {'type': type, 'reader': '1'}, note)
    note = ('Recognises the conditions from the spectra and the stated metadata, looks up the rule table of the '
            'type (built from the tuning half of the bench only), and runs its area method, with the error scaled '
            "by the rule; falls back in the table's order, then to the reader's p1p3. Each call's choice and "
            'reason are logged (recommend_log.csv beside the scores).')
    return _method(id_, 'recommender', 'The hybrid recommender, for %s' % _RECOMMENDER_TYPES[type],
                   dict.fromkeys(CHOICE_IDS), {'type': type}, note)


# one reference id per experiment type the rule table has a recommender for, then the reader's option for the
# types the reader's window gives (lss_core.fluorescence: one spectrum, a series in time, an XFNTR curve)
READER_OPTION_TYPES = ('time_series', 'single_spectrum', 'xfntr')
RECOMMENDER_IDS = (tuple('recommender:type=%s' % t for t in _RECOMMENDER_TYPES)
                   + tuple('recommender:type=%s/reader=1' % t for t in READER_OPTION_TYPES))


# ---- the run files' ids -----------------------------------------------------------------------------------

# the shootout's untuned methods that are not the reader's
_SHOOTOUT_OTHERS = (
    _xeray('xeray'),
    _pymca('pymca', label='PyMca as configured by default, SNIP 30 channels, Gaussian peaks'),
    _pymca('pymca_tails', tails='1', label='PyMca with tailed (Hypermet) peaks, SNIP 30 channels'),
    _pymca('pymca_snip60', bg='s60', label='PyMca, SNIP 60 channels (4 FWHM)'),
    _pymca('pymca_snip100', bg='s100', label='PyMca, SNIP 100 channels (6 FWHM)'),
    _pymca('pymca_poly', bg='c4', label='PyMca, no strip, linear polynomial continuum of order 5'),
    _pyxrf('pyxrf'),
    _larch('larch', error='none', label="Larch as configured, the series' sum then each spectrum, no error reported"),
    _larch('larch_each', each='1', label='Larch, each spectrum alone, with its standard error'),
)

# xrf_tune.VARIANTS, built the same way
_TUNED_IDS = (
    ['xeray:win=%s/wt=%d' % (w, t) for w in ('1.5', '2', '3') for t in (0, 1)]
    + ['pymca:tails=%d/bg=%s' % (t, b) for t in (0, 1) for b in ('s15', 's30', 's60', 's100', 'c2', 'c4')]
    + ['pyxrf:bgw=%s/wt=%s' % (w, t) for w in ('0.5', '1', '2', '4') for t in ('data', 'model')]
    + ['larch:scatter=%s/each=%d' % (s, e) for s in ('full', 'c2', 'narrow') for e in (0, 1)]
)
# xrf_tune.PROBES and PROBES2 (fairness probes) and SERIES (every library with the series step)
_PROBE_IDS = ['readereach:m=p1p3', 'readereach:m=p1p2p3',
              'pymca:tails=0/bg=s15/width=free', 'pymca:tails=0/bg=s30/width=free',
              'pymca:tails=0/bg=s15/range=narrow', 'pyxrf:bgw=0.5/wt=data/range=narrow',
              'larch:scatter=full/each=0/bg=1']
_SERIES_IDS = ['xeray:series=1', 'xeray:win=1.5/series=1',
               'pymca:tails=0/bg=s30/series=1', 'pymca:tails=0/bg=s30/series=1/cont=free',
               'pymca:tails=0/bg=s15/series=1', 'pymca:tails=0/bg=s15/series=1/cont=free',
               'pymca:tails=0/bg=s15/width=free/series=1', 'pymca:tails=0/bg=s15/width=free/series=1/cont=free']

_TUNED = {'xeray': _xeray, 'pymca': _pymca, 'pyxrf': _pyxrf, 'larch': _larch, 'template': _template,
          'sherpa': _sherpa, 'bayes': _bayes, 'recommender': _recommender}
# phase 4's reference methods, one per new engine (fitbench.adapters.REFERENCE)
_PHASE4_IDS = ['template:win=2/series=1', 'sherpa:stat=cash/bkg=poly', 'bayes:win=2/series=1']


def _tuned(id_):
    lib = id_.partition(':')[0]
    if lib == 'readereach':
        return _reader_each(id_)
    return _TUNED[lib](id_, **_settings(id_))


METHODS = tuple(_reader_methods()) + _SHOOTOUT_OTHERS + tuple(
    _tuned(i) for i in _TUNED_IDS + _PROBE_IDS + _SERIES_IDS + _PHASE4_IDS + list(RECOMMENDER_IDS))
