"""The studies already run, as catalog entries: the tool that ran each, its committed results and pages, the data
sources and experiment types it covers, the conditions it varies, the methods it scored and the scores it reports.

The method lists are the distinct `method` values of each study's committed `scores.csv` files (or, for a study
without one, the methods its page shows), written here as literals: this module reads no files."""
from fitbench.registry import Study

ALL_AXES = ('signal', 'scatter_proximity', 'family_lines', 'neighbours', 'detector', 'calibration', 'series')
SCORE_TABLE = ('bias', 'precision', 'pull_sd', 'failure_rate', 'time')   # from scores.csv
SERIES_TABLE = ('worst_point', 'shape_chi2')                             # from series_scores.csv

SHOOTOUT = 'docs/studies/xrf_shootout/'
MODELS = 'docs/studies/xrf_models/'
TUNE = 'docs/studies/xrf_shootout/tune/'

# The shootout's own methods: the reader's, then the other libraries' defaults.
SHOOTOUT_METHODS = ('window', 'fit_data', 'p1', 'p1p2p3', 'xeray', 'pymca', 'pymca_tails', 'pyxrf', 'larch',
                    'larch_each')
# The blanks' methods: the shootout's, the reader's single options and PyMca's other background settings.
BLANKS_METHODS = ('window', 'fit_data', 'p1', 'p1p2', 'p1p3', 'p1p2p3', 'xeray', 'pymca', 'pymca_tails',
                  'pymca_snip60', 'pymca_snip100', 'pymca_poly', 'pyxrf', 'larch')
MODELS_METHODS = ('window', 'fit_data', 'p1', 'p1p3', 'p1p2p3', 'xeray', 'pymca', 'pyxrf')

# Every setting of every library on the tuning grid, with the defaults (tune/* scores.csv).
TUNING_METHODS = (
    'window', 'fit_data', 'p1', 'p1p2', 'p1p3', 'p1p2p3',
    'xeray', 'xeray:win=1.5/wt=0', 'xeray:win=1.5/wt=1', 'xeray:win=2/wt=0', 'xeray:win=2/wt=1',
    'xeray:win=3/wt=0', 'xeray:win=3/wt=1',
    'pymca', 'pymca:tails=0/bg=c2', 'pymca:tails=0/bg=c4', 'pymca:tails=0/bg=s15', 'pymca:tails=0/bg=s30',
    'pymca:tails=0/bg=s60', 'pymca:tails=0/bg=s100', 'pymca:tails=1/bg=c2', 'pymca:tails=1/bg=c4',
    'pymca:tails=1/bg=s15', 'pymca:tails=1/bg=s30', 'pymca:tails=1/bg=s60', 'pymca:tails=1/bg=s100',
    'pyxrf', 'pyxrf:bgw=0.5/wt=data', 'pyxrf:bgw=0.5/wt=model', 'pyxrf:bgw=1/wt=data', 'pyxrf:bgw=1/wt=model',
    'pyxrf:bgw=2/wt=data', 'pyxrf:bgw=2/wt=model', 'pyxrf:bgw=4/wt=data', 'pyxrf:bgw=4/wt=model',
    'larch', 'larch_each', 'larch:scatter=c2/each=0', 'larch:scatter=c2/each=1', 'larch:scatter=full/each=0',
    'larch:scatter=full/each=1', 'larch:scatter=narrow/each=0', 'larch:scatter=narrow/each=1',
)

STUDIES = (
    Study(
        id='shootout',
        label='the shootout: synthetic spectra',
        tools=('tests/tools/xrf_shootout.py',),
        results=(SHOOTOUT + 'run',),
        docs=(SHOOTOUT + 'summary.md', SHOOTOUT + 'README.md', SHOOTOUT + 'tables.md'),
        sources=('synthetic',),
        experiments=('single_spectrum', 'xfntr'),
        conditions=ALL_AXES,
        methods=SHOOTOUT_METHODS,
        scores=SCORE_TABLE + SERIES_TABLE,
        note='The reader against PyMca, PyXRF, Larch and XeRay on 40 synthetic conditions (100 series of 10 '
             'spectra each) and on synthetic XFNTR curves. Larch was given the beam in eV here, so its numbers '
             'are wrong wherever an absorption edge sits above the beam; the Larch with the beam in keV study '
             'reruns it.',
    ),
    Study(
        id='shootout_measured',
        label='the shootout on the measured detector',
        tools=('tests/tools/xrf_shootout.py',),
        results=(SHOOTOUT + 'run_measured',),
        docs=(SHOOTOUT + 'summary.md', SHOOTOUT + 'README.md'),
        sources=('synthetic',),
        experiments=('single_spectrum', 'xfntr'),
        conditions=('signal', 'scatter_proximity', 'detector'),
        methods=SHOOTOUT_METHODS,
        scores=SCORE_TABLE + SERIES_TABLE,
        note='The shootout\'s methods on synthetic spectra built with the detector response and excitation '
             'scatter measured on the owner\'s public blanks: a weak and a strong line, at two beam energies. '
             'The run also holds one XFNTR curve on that detector (its series scores).',
    ),
    Study(
        id='shootout_pymca_settings',
        label='PyMca\'s background settings',
        tools=('tests/tools/xrf_shootout.py',),
        results=(SHOOTOUT + 'run_pymca',),
        docs=(SHOOTOUT + 'summary.md', SHOOTOUT + 'README.md'),
        sources=('synthetic',),
        experiments=('single_spectrum',),
        conditions=ALL_AXES,
        methods=('pymca_snip60', 'pymca_snip100', 'pymca_poly'),
        scores=SCORE_TABLE + SERIES_TABLE,
        note='PyMca with a wider SNIP background (60 and 100 channels) and with a polynomial continuum, on every '
             'shootout condition, to give it its best chance.',
    ),
    Study(
        id='larch_kev',
        label='Larch with the beam in keV',
        tools=('tests/tools/xrf_shootout.py',),
        results=(SHOOTOUT + 'run_larch_kev',),
        docs=(SHOOTOUT + 'summary.md', SHOOTOUT + 'tuning.md'),
        sources=('synthetic',),
        experiments=('single_spectrum', 'xfntr'),
        conditions=ALL_AXES,
        methods=('larch', 'larch_each'),
        scores=SCORE_TABLE + SERIES_TABLE,
        note='Larch rerun on every shootout condition and curve after the beam-energy unit was fixed (keV, not '
             'eV): these numbers replace the first run\'s for Larch.',
    ),
    Study(
        id='blanks',
        label='real blanks with synthetic lines',
        tools=('tests/tools/xrf_blanks.py',),
        results=(SHOOTOUT + 'run_blanks', SHOOTOUT + 'run_blanks_options'),
        docs=(SHOOTOUT + 'summary.md', SHOOTOUT + 'blanks_tables.md', SHOOTOUT + 'README.md'),
        sources=('blank_synthetic_line',),
        experiments=('single_spectrum', 'detection_limit'),
        conditions=('signal', 'scatter_proximity'),
        methods=BLANKS_METHODS,
        scores=SCORE_TABLE + ('false_signal',),
        note='Synthetic lines of known photons added to the ten clean committed blanks (three beam energies, two '
             'detectors), thinned to two background levels, at five line-to-background ratios including no '
             'line at all. The second results folder adds the reader\'s single options (fixed width; escapes '
             'removed) on the same spectra.',
    ),
    Study(
        id='real_series',
        label='real burn series checked against themselves',
        tools=('tests/tools/xrf_real_series.py',),
        results=(SHOOTOUT + 'run_real',),
        docs=(SHOOTOUT + 'summary.md', SHOOTOUT + 'real_tables.md'),
        sources=('real_series_self',),
        experiments=('time_series',),
        conditions=('signal', 'series'),
        methods=BLANKS_METHODS,
        scores=('self_bias', 'pull_sd', 'failure_rate', 'time'),
        note='Real lines in real excitation scatter: the private burn series, where the truth is not known. Each '
             'method\'s answers are checked against its own fit of the series\' sum, the spread of successive '
             'differences against its error bars, and Poisson twins resampled from the sum. Summary values '
             'per series only; the spectra stay private. Its table is series_scores.csv in a different form '
             'from the synthetic runs\' (no worst point or curve shape), so only the bias against its own sum, '
             'pull SD, failures and time are listed; the methods are those that table holds.',
    ),
    Study(
        id='scatter_models',
        label='modelled excitation scatter against the real blanks',
        tools=('tests/tools/xrf_models.py', 'tests/tools/xrf_blanks.py'),
        results=(MODELS + 'scatter',),
        docs=(MODELS + 'README.md', MODELS + 'walkthrough.md'),
        cells=(('modelled_scatter', 'single_spectrum'), ('blank_synthetic_line', 'single_spectrum')),
        sources=('modelled_scatter', 'blank_synthetic_line'),
        experiments=('single_spectrum',),
        conditions=('signal', 'scatter_proximity'),
        methods=MODELS_METHODS,
        scores=SCORE_TABLE + ('false_signal',),
        note='Can a model stand in for the real excitation scatter? Each blank is fitted with models of rising '
             'detail (Gaussian peaks only, the generator\'s defaults, the full model), twins are drawn from '
             'each model, and the methods\' biases on the twins are compared with those on the real blanks.',
    ),
    Study(
        id='line_shapes',
        label='real line shapes on both detectors',
        tools=('tests/tools/xrf_lineshape.py', 'tests/tools/xrf_blanks.py'),
        results=(MODELS + 'shape', MODELS + 'lines'),
        docs=(MODELS + 'README.md', MODELS + 'walkthrough.md'),
        sources=('blank_real_line_shape', 'blank_synthetic_line'),
        experiments=('single_spectrum',),
        conditions=('signal', 'scatter_proximity', 'detector'),
        methods=MODELS_METHODS,
        scores=SCORE_TABLE + ('false_signal',),
        note='Is a Gaussian enough for a real fluorescence line? The shapes of real lines are fitted on both '
             'detectors (the line shape table), then the blanks bench is rerun with lines of that measured shape '
             'beside Gaussian lines.',
    ),
    Study(
        id='scatter_energy',
        label='excitation scatter at other beam energies',
        tools=('tests/tools/xrf_scatter_energy.py',),
        results=(),
        docs=(MODELS + 'scatter_energy.md',),
        sources=('modelled_scatter',),
        experiments=('single_spectrum',),
        conditions=('scatter_proximity',),
        methods=(),
        scores=(),
        note='A design memo: how to synthesise the excitation scatter at a beam energy with no measured '
             'spectrum, checked by leaving each measured energy out in turn. It scores models of the excitation '
             'scatter by the counts they predict in the line windows, not line-fit methods, so it lists no '
             'methods and none '
             'of the bench\'s scores. Its tables read the owner\'s private spectra and stay private: it has no '
             'committed results folder, only the memo.',
    ),
    Study(
        id='tuning_synthetic',
        label='each library tuned on synthetic spectra',
        tools=('tests/tools/xrf_tune.py',),
        results=(TUNE + 'tune', TUNE + 'test', TUNE + 'test_blank_picks'),
        docs=(SHOOTOUT + 'tuning.md',),
        sources=('synthetic',),
        experiments=('single_spectrum', 'xfntr'),
        conditions=ALL_AXES,
        methods=TUNING_METHODS,
        scores=SCORE_TABLE + SERIES_TABLE,
        note='Each library gets a small grid of the settings its own documentation offers. One fixed setting is '
             'picked on tuning spectra and scored on test spectra the pick never saw; a third run scores the '
             'settings picked on the real blanks.',
    ),
    Study(
        id='tuning_real',
        label='each library tuned on real blanks',
        tools=('tests/tools/xrf_tune.py',),
        results=(TUNE + 'blanks_tune', TUNE + 'blanks_test', TUNE + 'blanks_line'),
        docs=(SHOOTOUT + 'tuning.md',),
        cells=(('blank_synthetic_line', 'single_spectrum'), ('blank_synthetic_line', 'detection_limit'),
               ('blank_real_line_shape', 'single_spectrum')),
        sources=('blank_synthetic_line', 'blank_real_line_shape'),
        experiments=('single_spectrum', 'detection_limit'),
        conditions=('signal', 'scatter_proximity', 'detector'),
        methods=TUNING_METHODS,
        scores=SCORE_TABLE + ('false_signal',),
        note='The same grid of settings on the real blanks with synthetic lines: picked on some blanks, scored '
             'on blanks the pick never saw, and scored again with lines of the measured real shape.',
    ),
    Study(
        id='fairness_probes',
        label='fairness probes',
        tools=('tests/tools/xrf_tune.py',),
        results=(TUNE + 'probe_synthetic', TUNE + 'probe_blanks', TUNE + 'probe2_synthetic',
                 TUNE + 'probe2_blanks'),
        docs=(SHOOTOUT + 'fairness.md',),
        cells=(('synthetic', 'single_spectrum'), ('synthetic', 'xfntr'),
               ('blank_synthetic_line', 'single_spectrum'), ('blank_synthetic_line', 'detection_limit')),
        sources=('synthetic', 'blank_synthetic_line'),
        experiments=('single_spectrum', 'xfntr', 'detection_limit'),
        conditions=ALL_AXES,
        methods=('readereach:m=p1p3', 'readereach:m=p1p2p3', 'pymca:tails=0/bg=s15/width=free',
                 'pymca:tails=0/bg=s30/width=free', 'pymca:tails=0/bg=s15/range=narrow',
                 'pyxrf:bgw=0.5/wt=data/range=narrow', 'larch:scatter=full/each=0/bg=1'),
        scores=SCORE_TABLE + SERIES_TABLE + ('false_signal',),
        note='Is the shootout fair? Probes that take away one asymmetry at a time between what each method is '
             'told and assumes: the reader without its series step, PyMca with its width free or a narrow fit '
             'range, PyXRF with a narrow range, Larch with a free continuum. Run on both benches with the '
             'committed seeds.',
    ),
    Study(
        id='series_step',
        label='every library with the series step',
        tools=('tests/tools/xrf_tune.py',),
        results=(TUNE + 'series_synthetic', TUNE + 'series_blanks', TUNE + 'series_blanks_line'),
        docs=(SHOOTOUT + 'series.md',),
        cells=(('synthetic', 'single_spectrum'), ('synthetic', 'xfntr'),
               ('blank_synthetic_line', 'single_spectrum'), ('blank_synthetic_line', 'detection_limit'),
               ('blank_real_line_shape', 'single_spectrum')),
        sources=('synthetic', 'blank_synthetic_line', 'blank_real_line_shape'),
        experiments=('single_spectrum', 'xfntr', 'detection_limit'),
        conditions=ALL_AXES,
        methods=('xeray:series=1', 'xeray:win=1.5/series=1', 'pymca:tails=0/bg=s15/series=1',
                 'pymca:tails=0/bg=s15/series=1/cont=free', 'pymca:tails=0/bg=s15/width=free/series=1',
                 'pymca:tails=0/bg=s15/width=free/series=1/cont=free', 'pymca:tails=0/bg=s30/series=1',
                 'pymca:tails=0/bg=s30/series=1/cont=free'),
        scores=SCORE_TABLE + SERIES_TABLE + ('false_signal',),
        note='XeRay and PyMca also take their shapes from the series\' sum first, then fit each spectrum with '
             'only the amplitudes free, as the reader, PyXRF and Larch do: every library on the same footing, '
             'on synthetic spectra and on the real blanks (Gaussian and measured line shapes).',
    ),
    Study(
        id='pathologies',
        label='bad fits and the misfit test',
        tools=('tests/tools/xrf_pathologies.py',),
        results=(SHOOTOUT + 'pathologies',),
        docs=(SHOOTOUT + 'pathologies.md',),
        sources=('synthetic',),
        experiments=('single_spectrum',),
        conditions=ALL_AXES,
        methods=('window', 'fit_data', 'p1', 'p1p2p3', 'xeray', 'pymca', 'pyxrf', 'larch_each'),
        scores=('bias', 'pull_sd'),
        note='What a bad fit looks like on one spectrum, redrawn from the shootout\'s seeds: XeRay winning with '
             'error bars too small, XeRay failing under harder excitation scatter, a gallery of other methods\' '
             'failures, and whether a misfit test (the Poisson deviance of the fit) would have warned. No '
             'scores table; the methods are those its page shows.',
    ),
    Study(
        id='replicates',
        label='replicates with every fit',
        tools=('tests/tools/xrf_replicates.py',),
        results=(SHOOTOUT + 'replicates',),
        docs=(SHOOTOUT + 'fairness.md', SHOOTOUT + 'series.md'),
        cells=(('synthetic', 'single_spectrum'), ('blank_synthetic_line', 'single_spectrum')),
        sources=('synthetic', 'blank_synthetic_line'),
        experiments=('single_spectrum',),
        conditions=('signal', 'scatter_proximity'),
        methods=('p1p3', 'p1p2p3', 'xeray', 'xeray:series=1', 'pymca', 'pymca:tails=0/bg=s15',
                 'pymca:tails=0/bg=s15/series=1', 'pymca:tails=0/bg=s30/series=1', 'pyxrf', 'larch'),
        scores=(),
        note='Pictures of three replicates per case with every method\'s fit over the data: two synthetic cases '
             '(the hard case, 100 photons) and two real blanks with synthetic lines; a second set with the series '
             'step for every library. Figures, not scores; the methods are those its pages show.',
    ),
    Study(
        id='walkthrough',
        label='an XRF test from raw spectrum to verdict',
        tools=('tests/tools/xrf_walkthrough.py',),
        results=(SHOOTOUT + 'walkthrough',),
        docs=(SHOOTOUT + 'walkthrough.md',),
        sources=('blank_synthetic_line',),
        experiments=('single_spectrum',),
        conditions=('signal',),
        methods=('window', 'fit_data', 'p1', 'p1p3', 'p1p2p3', 'xeray', 'pymca', 'pyxrf'),
        scores=('bias', 'pull_sd', 'false_signal'),
        note='One public blank followed step by step: a test spectrum with a known answer, the fit with its '
             'residuals, 500 spectra turned into a bias, pulls and a verdict, then every line strength and no '
             'line at all. No scores table; the methods are those its page shows.',
    ),
    Study(
        id='mca_fit_gauntlet',
        label='the reader\'s line-fit gauntlet',
        tools=('tests/tools/mca_fit_gauntlet.py',),
        results=('docs/comparisons_data/mca_fit_gauntlet',),
        docs=('docs/comparisons_data/mca_fit_gauntlet/summary.md', 'docs/studies/mca_fit/summary.md'),
        sources=('synthetic',),
        experiments=('single_spectrum', 'xfntr'),
        conditions=ALL_AXES,
        methods=('window',),
        scores=('bias', 'pull_sd', 'failure_rate', 'worst_point', 'shape_chi2'),
        note='The reader\'s own estimators on designed and random synthetic conditions and XFNTR series, judged '
             'as honest (pulls) or accurate (bias under 1 %). Only the window sum is a method registered here: '
             'the gauntlet\'s fits (the reader\'s line fit with free and fixed width, and the candidate fits '
             'with a free width, a stripped background, a known shape or reweighting) and its two-sided '
             'background comparator are named differently from the shootout\'s methods and are not catalogued '
             'yet. No scores table; its verdict tables carry the scores.',
    ),
)
