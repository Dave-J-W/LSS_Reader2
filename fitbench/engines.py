"""The fitting engines: the five libraries the XRF studies ran, and the contenders the scope plans
(docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md, section 6a).

``supports`` maps a choice id (fitbench.choices) to the options the engine can do. For an engine in the
repository it is the union of what its methods in fitbench.methods use, plus what its library offers that no
run has used yet (said in its note). For a planned engine it is what it is expected to do."""
from fitbench.choices import CHOICES
from fitbench.registry import Engine

# Every option of every choice (the ids of fitbench.choices), for the recommenders, which delegate.
ALL_OPTIONS = {c.id: tuple(o.id for o in c.options) for c in CHOICES}

ENGINES = (
    Engine('reader', "The reader's line fit and window sum", 'in_repo', 'lss_core', {
        'window': ('box',),
        'background': ('polynomial', 'none'),
        'lines': ('main',),
        'shape': ('gaussian',),
        'width': ('free', 'fixed_resolution'),
        'calibration': ('free_centre',),
        'escape': ('ignore', 'strip'),
        'statistics': ('data_weights', 'poisson'),
        'series': ('each', 'from_sum'),
        'error': ('fit', 'sqrt_counts'),
        'refusal': ('never', 'refuse', 'refuse_not_credible'),
    }, note='"Fit lines" (lss_core.peaks.fit_series): a Gaussian on a quadratic over the main line ± 2 FWHM, '
            'centre and width from the series\' sum, then each spectrum; and Sum All over the same box '
            '(lss_core.fluorescence.window_sum).'),
    Engine('xeray', 'XeRay, ported line for line from its MATLAB', 'in_repo', 'scipy', {
        'window': ('box',),
        'background': ('polynomial',),
        'lines': ('main',),
        'shape': ('gaussian',),
        'width': ('free',),
        'calibration': ('free_centre',),
        'escape': ('ignore',),
        'statistics': ('unweighted', 'model_weights'),
        'series': ('each', 'from_sum'),
        'error': ('sqrt_counts', 'fit'),
        'refusal': ('never',),
    }, note='XeRay (Z. Gong, Lee group, U. Chicago): one Gaussian on a straight line over a box around the main '
            'line, least squares with its own bounds (centre within 0.2 keV of the line). The port uses '
            'scipy.optimize.least_squares in place of MATLAB\'s lsqnonlin.'),
    Engine('pymca', 'PyMca', 'in_repo', 'PyMca5', {
        'window': ('lines_1kev', 'full'),
        'background': ('polynomial', 'snip', 'free_continuum'),
        'lines': ('all_elements',),
        'shape': ('gaussian', 'tails'),
        'width': ('free', 'fixed_resolution'),
        'calibration': ('refined',),
        'escape': ('model',),
        'statistics': ('data_weights', 'model_weights'),
        'series': ('each', 'from_sum'),
        'error': ('fit',),
        'refusal': ('never',),
    }, note='PyMca\'s ClassMcaTheory (V. A. Solé et al., Spectrochim. Acta B 62, 63 (2007)): every line of every '
            'element present at its own ratios, the Rayleigh and Compton peaks of the excitation scatter and the '
            'Si escape peaks; zero and gain refined.'),
    Engine('pyxrf', "PyXRF's engine (scikit-beam)", 'in_repo', 'scikit-beam', {
        'window': ('lines_1kev', 'full'),
        'background': ('snip',),
        'lines': ('all_elements',),
        'shape': ('tails',),
        'width': ('fixed_resolution',),
        'calibration': ('fixed',),
        'escape': ('ignore', 'model'),
        'statistics': ('data_weights', 'model_weights'),
        'series': ('from_sum',),
        'error': ('fit', 'none'),
        'refusal': ('never',),
    }, note='scikit-beam\'s xrf_model, which PyXRF (NSLS-II) calls: a nonlinear fit of the series\' sum '
            '(strategy fit_with_tail), then each spectrum by weighted non-negative least squares. Escape peaks '
            'can be modelled (its si_escape parameter); no run has used that yet.'),
    Engine('larch', 'Larch', 'in_repo', 'xraylarch', {
        'window': ('lines_1kev', 'full'),
        'background': ('none', 'free_continuum'),
        'lines': ('all_elements',),
        'shape': ('tails',),
        'width': ('free', 'fixed_resolution'),
        'calibration': ('fixed',),
        'escape': ('model',),
        'statistics': ('data_weights',),
        'series': ('each', 'from_sum'),
        'error': ('fit', 'none'),
        'refusal': ('never',),
    }, note='larch.xrf.xrf_model (M. Newville): Hypermet peaks for the lines and the excitation scatter, Si '
            'escape, a nonlinear fit of the series\' sum or of each spectrum. The detector width can be refined '
            '(vary_noise); no run has used that yet.'),
    Engine('sherpa', "Sherpa, X-ray astronomy's fitting library", 'in_repo', 'sherpa', {
        'window': ('box',),
        'background': ('polynomial', 'template'),
        'lines': ('main',),
        'shape': ('gaussian',),
        'width': ('free',),
        'calibration': ('free_centre',),
        'escape': ('ignore',),
        'statistics': ('poisson', 'wstat'),
        'series': ('each', 'from_sum'),
        'error': ('profile',),
        'refusal': ('refuse',),
    }, note='Sherpa (the Chandra X-ray Center\'s fitting library; tests/tools/xrf_sherpa.py, run in its own '
            'environment). The line is a Gaussian whose height is set by its area (Sherpa calls this shape '
            'NormGauss1D), over the main line ± 2 FWHM, its centre within half a FWHM of the line and its width '
            'within 0.5 to 2 times the detector\'s. Under it, either a quadratic, or the measured blank itself '
            'with only its height free (a "table model": a fixed list of values, one per channel). The fit '
            'maximises Cash\'s statistic (the Poisson likelihood); or the W statistic, which is given the '
            'blank\'s own counts as a second measurement and works out the background from both, the blank\'s '
            'exposure being the data\'s (W needs the blank, so it is not one factor from the quadratic). Centre '
            'and width from the series\' sum, or each spectrum alone. The error comes from Sherpa\'s conf: the '
            'line\'s area is moved up and down, refitting everything else each time, until the fit is worse by '
            'the amount that marks one standard deviation (a profile likelihood). A series whose sum cannot be '
            'fitted, or a condition with no other blank, gets no number.'),
    Engine('gamma', 'A gamma-spectroscopy peak-fitting tool', 'planned', '', {},
           note='The tool is not chosen yet; what it supports is declared when it is.'),
    Engine('bayes', 'A Bayesian fit of the line area', 'in_repo', 'numpy, scipy', {
        'window': ('box',),
        'background': ('polynomial',),
        'lines': ('main',),
        'shape': ('gaussian',),
        'width': ('free', 'fixed_resolution'),
        'calibration': ('free_centre',),
        'escape': ('model', 'ignore'),
        'statistics': ('poisson',),
        'series': ('each', 'from_sum'),
        'error': ('posterior',),
        'refusal': ('refuse',),
    }, note='tests/tools/xrf_bayes.py. The reader\'s model: a Gaussian on a quadratic over the main line ± 2 '
            'FWHM, its centre (within half a FWHM of the line) and width from the series\' sum by Poisson '
            'likelihood, or the width fixed at the detector\'s. Then, for each spectrum, it works out how '
            'probable each value of the line\'s photons is given the counts (the posterior), with the three '
            'background terms left free, by a random walk that visits values in proportion to that probability '
            '(a Metropolis chain: 10 000 steps, the first 2 000 dropped), the area kept ≥ 0. The Si escape is a '
            'fixed part of the model (what the reader\'s escape strip would take off, added to the expected '
            'counts so the data stay Poisson counts). The estimate is the middle of the walk\'s values of the '
            'area (the median), the error half the range holding its central 68 %. A flat prior on the area, or '
            'Jeffreys\' (a setting, not a choice). A walk with fewer than 200 effectively independent samples '
            'gives no number.'),
    Engine('template', "A template fit with a measured blank as the excitation scatter's shape", 'in_repo',
           'numpy, scipy', {
               'window': ('box',),
               'background': ('template',),
               'lines': ('main',),
               'shape': ('gaussian',),
               'width': ('free',),
               'calibration': ('free_centre',),
               'escape': ('ignore',),
               'statistics': ('poisson',),
               'series': ('each', 'from_sum'),
               'error': ('fit',),
               'refusal': ('refuse',),
           }, note='tests/tools/xrf_template.py: a blank measured apart from the data, its height free, plus a '
                   'Gaussian, by Poisson likelihood over the main line ± 2 FWHM; centre and width from the series\' '
                   'sum, or each spectrum alone; the error from how sharply the likelihood falls off around its '
                   'best value (its curvature). The blank (tests/tools/xrf_template_source.py) has the data\'s '
                   'exposure: on the synthetic bench an independent draw of the condition\'s excitation scatter, one '
                   'per replicate series; on the real blanks another blank of the same beam energy, thinned to the '
                   'data\'s exposure. Where a beam energy has only one blank there is no template and no number. '
                   'Three settings that are not choices: a ten times longer blank (on the real blanks only where '
                   'the other blank holds the counts), the blank smoothed, and the blank\'s counting noise added to '
                   'the error (to first order, about 0.73 times its real size on a sparse box).'),
    Engine('recommender', 'The hybrid recommender', 'in_repo', 'fitbench', dict(ALL_OPTIONS),
           note='tests/tools/xrf_recommend.py: recognises the conditions from the spectra and the stated metadata '
                '(lss_core.xrf_conditions), looks up the rule table built from the tuning half of the bench '
                '(fitbench.rules, docs/studies/fitbench/rules.json) for the experiment type, and runs the area '
                "method it names (and the error method, where it differs), falling back in the table's order and "
                "then to the reader's p1p3 where a method gives no number. It can do every option, since it "
                'delegates; its methods make their choices per call, so its ids set none.'),
    Engine('ml_recommender', 'A machine-learned recommender', 'planned', 'fitbench', dict(ALL_OPTIONS),
           note='Later: the same inputs as the hybrid recommender, a learned choice instead of a table. Every '
                'option, since it delegates.'),
)
