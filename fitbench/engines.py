"""The fitting engines: the five libraries the XRF studies ran, and the contenders the scope plans
(docs/superpowers/specs/2026-11-29-xrf-fitbench-design.md, section 6a).

``supports`` maps a choice id (fitbench.choices) to the options the engine can do. For an engine in the
repository it is the union of what its methods in fitbench.methods use, plus what its library offers that no
run has used yet (said in its note). For a planned engine it is what it is expected to do."""
from fitbench.registry import Engine

# Every option of every choice (the ids of fitbench.choices), for the recommenders, which delegate.
ALL_OPTIONS = {
    'window': ('box', 'lines_1kev', 'full'),
    'background': ('polynomial', 'snip', 'template', 'none', 'free_continuum'),
    'lines': ('main', 'family', 'all_elements'),
    'shape': ('gaussian', 'tails', 'measured'),
    'width': ('free', 'fixed_resolution'),
    'calibration': ('free_centre', 'fixed', 'refined'),
    'escape': ('ignore', 'strip', 'model'),
    'statistics': ('unweighted', 'data_weights', 'poisson', 'model_weights', 'wstat'),
    'series': ('each', 'from_sum', 'joint'),
    'error': ('fit', 'sqrt_counts', 'profile', 'posterior', 'bootstrap', 'none'),
    'refusal': ('never', 'refuse'),
}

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
        'refusal': ('never', 'refuse'),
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
    Engine('sherpa', "Sherpa, X-ray astronomy's fitting library", 'planned', 'sherpa', {
        'background': ('template',),
        'statistics': ('poisson', 'wstat'),
        'error': ('profile',),
    }, note='Poisson fitting at low counts (the Cash and W statistics), with the background modelled from a '
            'separately measured background spectrum, which is what a blank is.'),
    Engine('gamma', 'A gamma-spectroscopy peak-fitting tool', 'planned', '', {},
           note='The tool is not chosen yet; what it supports is declared when it is.'),
    Engine('bayes', 'A Bayesian fit of the line area', 'planned', '', {
        'error': ('posterior',),
    }, note='Samples the full posterior of the line area, for honest errors at low counts and near boundaries.'),
    Engine('template', "A template fit with a measured blank as the excitation scatter's shape", 'planned', '', {
        'background': ('template',),
    }, note='Uses a contributor\'s measured blank as the shape of the excitation scatter.'),
    Engine('recommender', 'The hybrid recommender', 'planned', 'fitbench', dict(ALL_OPTIONS),
           note='Recognises the conditions, looks up the rule table and runs the method it names: it can do '
                'every option, since it delegates.'),
    Engine('ml_recommender', 'A machine-learned recommender', 'planned', 'fitbench', dict(ALL_OPTIONS),
           note='Later: the same inputs as the hybrid recommender, a learned choice instead of a table. Every '
                'option, since it delegates.'),
)
