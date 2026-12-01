"""The committed results folders, one run entry each: the tool and arguments that made the folder, the draws'
seed, and what it covers (data sources, experiment types and methods).

`args` leave out `--out` and `--jobs`: the runner adds them. A run made by a stage of `xrf_tune.py` writes into a
sub-folder of `--out`, named in its note. The method lists are the distinct `method` values of each folder's
score files (scores.csv, series_scores.csv, zero.csv), in the order of the folder's log, written here as
literals: this module reads no files."""
from fitbench.registry import Run

COMMITTED_SEED = 20261125      # the committed runs' draws
TUNING_SEED = 20261129         # the tuning draws of xrf_tune.py (stage 'tune' on both benches)

SHOOTOUT = 'tests/tools/xrf_shootout.py'
BLANKS = 'tests/tools/xrf_blanks.py'
TUNE_TOOL = 'tests/tools/xrf_tune.py'
REAL = 'tests/tools/xrf_real_series.py'

S = 'docs/studies/xrf_shootout/'
M = 'docs/studies/xrf_models/'
T = S + 'tune/'

SYN = ('synthetic',)
SYN_X = ('single_spectrum', 'xfntr')           # spectra and XFNTR curves (a folder with series_scores.csv)
BLANK = ('blank_synthetic_line',)
BLANK_X = ('single_spectrum', 'detection_limit')   # spectra with lines and with no line (zero.csv)

# The shootout's first run: the 40 conditions and 7 XFNTR curves the tool had then (the measured-detector ones
# came later and are in their own run), in the order of its conditions.csv.
FIRST_CONDITIONS = (
    'clean,smooth,hard,hard_strong,hard_low,hard_11keV,hard_12keV,hard_14keV,fe_easy,counts_30,counts_60,'
    'counts_100,counts_200,counts_400,counts_1000,counts_3000,counts_10000,zn_cu_0.3,zn_cu_1,zn_cu_3,ga_by_zn,'
    'co_by_fe,fe_by_mn,as_by_pb,br_13.6keV,br_14keV,sr_16.2keV,er_L_10keV,lu_L_10keV,offset_-0.02,offset_+0.02,'
    'gain_-0.003,gain_+0.003,tail_3pc,shelf_0.5pc,escape_x3,fwhm_250,hard_shells,hard_wing0.5,single,'
    'xfntr_br_14keV,xfntr_er_L,xfntr_hard,xfntr_hard_12keV,xfntr_hard_cu,xfntr_smooth,xfntr_smooth_weak')

SHOOTOUT_METHODS = ('window', 'fit_data', 'p1', 'p1p2p3', 'xeray', 'pymca', 'pymca_tails', 'pyxrf', 'larch',
                    'larch_each')
PYMCA_SETTINGS = ('pymca_snip60', 'pymca_snip100', 'pymca_poly')
BLANKS_METHODS = ('window', 'fit_data', 'p1', 'p1p2p3', 'xeray', 'pymca', 'pymca_tails', 'pyxrf', 'larch',
                  'pymca_snip60', 'pymca_snip100', 'pymca_poly')
REAL_METHODS = BLANKS_METHODS + ('p1p2', 'p1p3')
MODELS_METHODS = ('window', 'fit_data', 'p1', 'p1p3', 'p1p2p3', 'xeray', 'pymca', 'pyxrf')

# xrf_tune.py's grid: every setting of every library, with the reader's methods (stage 'tune', both benches)
TUNING_GRID = (
    'window', 'fit_data', 'p1', 'p1p2', 'p1p3', 'p1p2p3',
    'xeray:win=1.5/wt=0', 'xeray:win=1.5/wt=1', 'xeray:win=2/wt=0', 'xeray:win=2/wt=1', 'xeray:win=3/wt=0',
    'xeray:win=3/wt=1',
    'pymca:tails=0/bg=s15', 'pymca:tails=0/bg=s30', 'pymca:tails=0/bg=s60', 'pymca:tails=0/bg=s100',
    'pymca:tails=0/bg=c2', 'pymca:tails=0/bg=c4', 'pymca:tails=1/bg=s15', 'pymca:tails=1/bg=s30',
    'pymca:tails=1/bg=s60', 'pymca:tails=1/bg=s100', 'pymca:tails=1/bg=c2', 'pymca:tails=1/bg=c4',
    'pyxrf:bgw=0.5/wt=data', 'pyxrf:bgw=0.5/wt=model', 'pyxrf:bgw=1/wt=data', 'pyxrf:bgw=1/wt=model',
    'pyxrf:bgw=2/wt=data', 'pyxrf:bgw=2/wt=model', 'pyxrf:bgw=4/wt=data', 'pyxrf:bgw=4/wt=model',
    'larch:scatter=full/each=0', 'larch:scatter=full/each=1', 'larch:scatter=c2/each=0',
    'larch:scatter=c2/each=1', 'larch:scatter=narrow/each=0', 'larch:scatter=narrow/each=1',
)
PROBES = ('readereach:m=p1p3', 'readereach:m=p1p2p3', 'pymca:tails=0/bg=s15/width=free',
          'pymca:tails=0/bg=s30/width=free', 'pymca:tails=0/bg=s15/range=narrow',
          'pyxrf:bgw=0.5/wt=data/range=narrow')
PROBES2 = ('larch:scatter=full/each=0/bg=1',)
SERIES = ('xeray:series=1', 'xeray:win=1.5/series=1', 'pymca:tails=0/bg=s30/series=1',
          'pymca:tails=0/bg=s30/series=1/cont=free', 'pymca:tails=0/bg=s15/series=1',
          'pymca:tails=0/bg=s15/series=1/cont=free', 'pymca:tails=0/bg=s15/width=free/series=1',
          'pymca:tails=0/bg=s15/width=free/series=1/cont=free')


def _methods(ms):
    return ('--methods', ','.join(ms))


def _shootout(*extra, methods):
    """xrf_shootout.py as the committed runs called it: 100 replicates, 40 per XFNTR curve, 5 per task."""
    return ('--replicates', '100', '--series-replicates', '40', '--chunk', '5') + extra + _methods(methods)


def _blanks(*extra, methods, chunk=True):
    """xrf_blanks.py: 50 series of 10 spectra per condition."""
    return ('--replicates', '50') + (('--chunk', '5') if chunk else ()) + extra + _methods(methods)


def _stage(bench, stage):
    return ('--bench', bench, '--stage', stage)


def _tune_note(sub, what):
    return ('Made by a stage of xrf_tune.py (the stage and bench in args), which writes into the sub-folder %s/ '
            'of --out (the committed --out is %s). %s' % (sub, T.rstrip('/'), what))


# What changed after a run was made: (engine id, the commit that changed it, plain reason). A run's differences in
# that engine's methods are expected; the other engines' numbers must be remade exactly.
READER_CHANGED = (
    # found by bisecting (phase 2b): the MCA fit changes of 2026-11-26 change nothing on these conditions; this
    # one does. The old code at 45d82d4 remakes the committed numbers exactly in the fitting environment.
    ('reader', '15dd29c', "the reduction's default error model became the budget model (2026-11-28), which moves "
                          "each channel's error by a few parts in 1e5. The window sum moves in the sixth digit, and "
                          "a line fit that succeeds at both versions by less than 1e-3. But one to three series of ten "
                          "can flip between no number and a degenerate fit, and the condition's mean, SD, pull SD "
                          "and error ratio move with them: even one series flipping (0 to 10 of 500 failed) moves "
                          "a row by over 50 %. It happens most where many sum fits fail (up to 98 %: near the "
                          "detection limit, but also with overlapping lines, a calibration offset, three times the "
                          "escapes, the measured detector, and La L or Cr K at ratio 0.3 on the 6.1 keV blanks). Those degenerate fits are issue 259, refused by the "
                          "app's fit since 2026-11-29 (#260); fitbench's plain ids keep the old behaviour, its "
                          "'+credible' ids have the new one"),
)
LARCH_CHANGED = (
    ('larch', '78338b3', "Larch: the beam in keV (it had been given in eV, so it modelled a 10 MeV beam) and "
                         "each element's starting amplitude from the counts, 2026-11-28"),
    ('larch', 'c57e74b', "Larch: the starting amplitudes as the XRF session's, 2026-11-28"),
)

# xrf_tune.py's TUNE_BLANKS: the blanks the stage 'tune' of the blanks bench tunes on, in its order (the
# runner's quick slice of tuning_blanks_tune is a leading slice of them)
TUNE_BLANKS = ('E10-k', 'E9.2-a', 'E9.2-b', 'E6.1-a', 'E6.1-b')

RUNS = (
    # the shootout and its companions (xrf_shootout.py)
    Run(id='shootout_run', study='shootout', folder=S + 'run', tool=SHOOTOUT,
        args=_shootout('--conditions', FIRST_CONDITIONS, methods=SHOOTOUT_METHODS),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X, methods=SHOOTOUT_METHODS,
        note='The first shootout run: 40 conditions and 7 XFNTR curves, 100 series each (40 per curve). The tool '
             'has gained conditions since, so the run names its own; its methods are named too, because the '
             'tool\'s default list has grown.', changed_since=READER_CHANGED + LARCH_CHANGED),
    Run(id='shootout_measured_run', study='shootout_measured', folder=S + 'run_measured', tool=SHOOTOUT,
        args=_shootout('--conditions', 'measured,measured_strong,measured_12keV,xfntr_measured',
                       '--seed-index', 'filtered', methods=SHOOTOUT_METHODS),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X, methods=SHOOTOUT_METHODS,
        note='The measured-detector conditions, added after the first run: three conditions and one XFNTR '
             'curve. It was made when a condition\'s draws were numbered by its place in the filtered list '
             '(here 0 to 2, and 0 for the curve), not in the full design: --seed-index filtered remakes it.', changed_since=READER_CHANGED + LARCH_CHANGED),
    Run(id='shootout_pymca_run', study='shootout_pymca_settings', folder=S + 'run_pymca', tool=SHOOTOUT,
        args=_shootout(methods=PYMCA_SETTINGS),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X, methods=PYMCA_SETTINGS,
        note='PyMca\'s other background settings on every condition and curve (43 and 8).'),
    Run(id='larch_kev_run', study='larch_kev', folder=S + 'run_larch_kev', tool=SHOOTOUT,
        args=('--replicates', '100', '--series-replicates', '40') + _methods(('larch', 'larch_each')),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X, methods=('larch', 'larch_each'),
        note='Larch with the beam in keV on every condition and curve (43 and 8); the default replicates and '
             'tasks of 10.'),

    # real blanks with synthetic lines (xrf_blanks.py)
    Run(id='blanks_run', study='blanks', folder=S + 'run_blanks', tool=BLANKS,
        args=_blanks(methods=BLANKS_METHODS),
        seed=COMMITTED_SEED, sources=BLANK, experiments=BLANK_X, methods=BLANKS_METHODS,
        note='240 conditions on the ten clean blanks, 50 series of 10 each.', changed_since=READER_CHANGED + LARCH_CHANGED),
    Run(id='blanks_options_run', study='blanks', folder=S + 'run_blanks_options', tool=BLANKS,
        args=_blanks(methods=('p1p2', 'p1p3')),
        seed=COMMITTED_SEED, sources=BLANK, experiments=BLANK_X, methods=('p1p2', 'p1p3'),
        note='The reader\'s single options (fixed width; escapes removed) on the same spectra as the blanks run.',
        changed_since=READER_CHANGED),

    # the private burn series (xrf_real_series.py)
    Run(id='real_series_run', study='real_series', folder=S + 'run_real', tool=REAL,
        args=('--twins', '20') + _methods(REAL_METHODS),
        seed=COMMITTED_SEED, sources=('real_series_self',), experiments=('time_series',), methods=REAL_METHODS,
        private=True,
        note='Needs the decrypted private burn bundle (the tool\'s --bundle, default the private sample data '
             'folder): without it the run cannot be remade. Only summary values per series are committed. The '
             'twins\' seed is fixed in the tool (20261125 with the series\' name).'),

    # modelled excitation scatter: xrf_blanks.py on the model twins of the blanks (made by xrf_models.py scatter)
    Run(id='scatter_models_generator', study='scatter_models', folder=M + 'scatter/run_generator', tool=BLANKS,
        args=_blanks('--blank-dir', M + 'scatter/twins_generator', methods=MODELS_METHODS, chunk=False),
        seed=COMMITTED_SEED, sources=('modelled_scatter',), experiments=('single_spectrum',),
        methods=MODELS_METHODS,
        note='The blanks bench on twins of the blanks drawn from the generator\'s default model of the '
             'excitation scatter (committed beside it, made by xrf_models.py scatter).', changed_since=READER_CHANGED),
    Run(id='scatter_models_gaussian', study='scatter_models', folder=M + 'scatter/run_gaussian', tool=BLANKS,
        args=_blanks('--blank-dir', M + 'scatter/twins_gaussian', methods=MODELS_METHODS, chunk=False),
        seed=COMMITTED_SEED, sources=('modelled_scatter',), experiments=('single_spectrum',),
        methods=MODELS_METHODS,
        note='The blanks bench on twins drawn from a model of Gaussian peaks only (committed beside it).', changed_since=READER_CHANGED),
    Run(id='scatter_models_full', study='scatter_models', folder=M + 'scatter/run_full', tool=BLANKS,
        args=_blanks('--blank-dir', M + 'scatter/twins_full', methods=MODELS_METHODS, chunk=False),
        seed=COMMITTED_SEED, sources=('modelled_scatter',), experiments=('single_spectrum',),
        methods=MODELS_METHODS,
        note='The blanks bench on twins drawn from the full model of the excitation scatter (committed beside '
             'it).', changed_since=READER_CHANGED),
    Run(id='scatter_models_full_redraw', study='scatter_models', folder=M + 'scatter/run_full_redraw',
        tool=BLANKS,
        args=_blanks('--blank-dir', M + 'scatter/twins_full_redraw', methods=MODELS_METHODS, chunk=False),
        seed=COMMITTED_SEED, sources=('modelled_scatter',), experiments=('single_spectrum',),
        methods=MODELS_METHODS,
        note='The same full model with fresh twins (xrf_models.py scatter --models full --redraw): the floor '
             'of the comparison.', changed_since=READER_CHANGED),

    # line shapes (xrf_blanks.py --line-shape)
    Run(id='line_shapes_gaussian', study='line_shapes', folder=M + 'shape/run_gaussian', tool=BLANKS,
        args=_blanks('--line-shape', 'gaussian', methods=MODELS_METHODS, chunk=False),
        seed=COMMITTED_SEED, sources=BLANK, experiments=('single_spectrum',), methods=MODELS_METHODS,
        note='Gaussian lines (no tail, no shelf) in the real blanks, beside the measured shape: a synthetic '
             'line, so its data source is the real blank with a synthetic line.', changed_since=READER_CHANGED),
    Run(id='line_shapes_line', study='line_shapes', folder=M + 'shape/run_line', tool=BLANKS,
        args=_blanks('--line-shape', 'line', methods=MODELS_METHODS, chunk=False),
        seed=COMMITTED_SEED, sources=('blank_real_line_shape',), experiments=('single_spectrum',),
        methods=MODELS_METHODS,
        note='Lines of the shape measured on both detectors (the line shape table) in the real blanks.',
        changed_since=READER_CHANGED),

    # each library tuned on synthetic spectra (xrf_tune.py, synthetic bench)
    Run(id='tuning_tune', study='tuning_synthetic', folder=T + 'tune', tool=TUNE_TOOL,
        args=_stage('synthetic', 'tune'),
        seed=TUNING_SEED, sources=SYN, experiments=('single_spectrum',), methods=TUNING_GRID,
        note=_tune_note('tune', 'The grid on the 43 conditions with the tuning draws, 10 series each, no '
                                'XFNTR curves; it also writes picks.json in --out.')),
    Run(id='tuning_test', study='tuning_synthetic', folder=T + 'test', tool=TUNE_TOOL,
        args=_stage('synthetic', 'test'),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X,
        methods=('p1p3', 'xeray:win=1.5/wt=0', 'pymca:tails=0/bg=s30', 'pyxrf:bgw=4/wt=data',
                 'larch:scatter=narrow/each=1', 'p1', 'p1p2p3', 'xeray', 'pymca', 'pyxrf', 'larch',
                 'larch_each'),
        note=_tune_note('test', 'The picks (read from picks.json in --out) and the defaults on the committed '
                                'draws, conditions and curves.')),
    Run(id='tuning_cross', study='tuning_synthetic', folder=T + 'test_blank_picks', tool=TUNE_TOOL,
        args=_stage('synthetic', 'cross'),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X,
        methods=('pymca:tails=0/bg=s15', 'pyxrf:bgw=2/wt=model', 'larch:scatter=c2/each=0'),
        note=_tune_note('test_blank_picks', 'The settings picked on the real blanks (read from '
                                            'picks_blanks.json in --out) that test/ does not already hold.')),

    # each library tuned on real blanks (xrf_tune.py --bench blanks)
    Run(id='tuning_blanks_tune', study='tuning_real', folder=T + 'blanks_tune', tool=TUNE_TOOL,
        args=_stage('blanks', 'tune') + ('--seed-index', 'filtered'),
        seed=TUNING_SEED, sources=BLANK, experiments=BLANK_X, methods=TUNING_GRID,
        note=_tune_note('blanks_tune', 'The grid on five of the blanks with the tuning draws, 20 series each; '
                                       'it also writes picks_blanks.json in --out. A subset of the blanks, seeded by its '
                                       'place in the asked-for list: --seed-index filtered remakes it.')),
    Run(id='tuning_blanks_test', study='tuning_real', folder=T + 'blanks_test', tool=TUNE_TOOL,
        args=_stage('blanks', 'test'),
        seed=COMMITTED_SEED, sources=BLANK, experiments=BLANK_X,
        methods=('p1p3', 'xeray:win=1.5/wt=0', 'pymca:tails=0/bg=s30', 'pyxrf:bgw=4/wt=data',
                 'larch:scatter=narrow/each=1', 'p1p2p3', 'pymca:tails=0/bg=s15', 'pyxrf:bgw=2/wt=model',
                 'larch:scatter=c2/each=0', 'p1', 'xeray', 'pymca', 'pyxrf', 'larch', 'larch_each'),
        note=_tune_note('blanks_test', 'Both benches\' picks and the defaults on all ten blanks with the '
                                       'committed draws.')),
    Run(id='tuning_blanks_line', study='tuning_real', folder=T + 'blanks_line', tool=TUNE_TOOL,
        args=_stage('blanks', 'line'),
        seed=COMMITTED_SEED, sources=('blank_real_line_shape',), experiments=('single_spectrum',),
        methods=('p1p3', 'xeray:win=1.5/wt=0', 'pymca:tails=0/bg=s30', 'pyxrf:bgw=4/wt=data', 'p1p2p3',
                 'pymca:tails=0/bg=s15', 'pyxrf:bgw=2/wt=model', 'larch:scatter=c2/each=0', 'p1', 'xeray',
                 'pymca', 'pyxrf', 'larch'),
        note=_tune_note('blanks_line', 'The same, with lines of the measured real shape; Larch fitting each '
                                       'spectrum alone left out.')),

    # fairness probes (xrf_tune.py, stages probe and probe2)
    Run(id='probes_synthetic', study='fairness_probes', folder=T + 'probe_synthetic', tool=TUNE_TOOL,
        args=_stage('synthetic', 'probe'),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X, methods=PROBES,
        note=_tune_note('probe_synthetic', 'The first probes on the shootout\'s conditions and curves.')),
    Run(id='probes_blanks', study='fairness_probes', folder=T + 'probe_blanks', tool=TUNE_TOOL,
        args=_stage('blanks', 'probe'),
        seed=COMMITTED_SEED, sources=BLANK, experiments=BLANK_X, methods=PROBES,
        note=_tune_note('probe_blanks', 'The first probes on the real blanks.')),
    Run(id='probe2_synthetic', study='fairness_probes', folder=T + 'probe2_synthetic', tool=TUNE_TOOL,
        args=_stage('synthetic', 'probe2'),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X, methods=PROBES2,
        note=_tune_note('probe2_synthetic', 'Larch with its own continuum, on the shootout\'s conditions and '
                                            'curves.')),
    Run(id='probe2_blanks', study='fairness_probes', folder=T + 'probe2_blanks', tool=TUNE_TOOL,
        args=_stage('blanks', 'probe2'),
        seed=COMMITTED_SEED, sources=BLANK, experiments=BLANK_X, methods=PROBES2,
        note=_tune_note('probe2_blanks', 'Larch with its own continuum, on the real blanks.')),

    # every library with the series step (xrf_tune.py, stages series and series_line)
    Run(id='series_synthetic', study='series_step', folder=T + 'series_synthetic', tool=TUNE_TOOL,
        args=_stage('synthetic', 'series'),
        seed=COMMITTED_SEED, sources=SYN, experiments=SYN_X, methods=SERIES,
        note=_tune_note('series_synthetic', 'XeRay and PyMca with the series step, on the shootout\'s '
                                            'conditions and curves.')),
    Run(id='series_blanks', study='series_step', folder=T + 'series_blanks', tool=TUNE_TOOL,
        args=_stage('blanks', 'series'),
        seed=COMMITTED_SEED, sources=BLANK, experiments=BLANK_X, methods=SERIES,
        note=_tune_note('series_blanks', 'The same on the real blanks.')),
    Run(id='series_blanks_line', study='series_step', folder=T + 'series_blanks_line', tool=TUNE_TOOL,
        args=_stage('blanks', 'series_line'),
        seed=COMMITTED_SEED, sources=('blank_real_line_shape',), experiments=('single_spectrum',),
        methods=SERIES,
        note=_tune_note('series_blanks_line', 'The same on the real blanks with lines of the measured real '
                                              'shape.')),
)


# ---- the equal-terms grid (fitbench.grid; phase 3) ------------------------------------------------------------
# Kept out of RUNS on purpose (this tuple is the "kind: grid" mark): the grid's folders have no committed files
# yet, and its tuned one-factor ids are not registered methods (fitbench.methods) nor in any study, so in RUNS
# they would fail the registry's validation (folder must exist, methods must be registered and the study's) and
# with it `render`, `check`, `check-quick` and the catalog tests, which all read RUNS. `python -m fitbench
# equal-terms` reads these folders. Once the grid's results are committed, a study and the methods can be added
# and the entries moved into RUNS.
from fitbench import grid as _grid      # noqa: E402  (grid imports no run)

EQ = 'docs/studies/fitbench/equal_terms/'


def _grid_run(bench, sources, experiments, part=1):
    sub = _grid.folder(bench, part)
    what = {
        1: "Each engine's base and every one-factor change from it",
        2: "The methods changed or added since the first grid, with their bases: the one-factor changes from a "
           "base that fits each spectrum alone (fitbench.grid.EACH_BASE), and the first grid's changes whose "
           "tool code changed (fitbench.grid.RERUN)",
        3: "Phase 4's template fit and Bayesian fit: their bases, every one-factor change from them, and the "
           "settings that are not choices (fitbench.grid.PART_BASES, SETTING_VARIANTS)",
        4: "Phase 4's Sherpa: its two bases (Cash's statistic on a quadratic and on the measured blank) and the "
           "one-factor changes from them (fitbench.grid.PART_BASES). Run with the interpreter of Sherpa's own "
           "environment, xrf-sherpa (docs/notes/2026-11-30-sherpa-environment.md), not the fitting environment's",
    }[part]
    return Run(id=sub, study='equal_terms', folder=EQ + sub, tool=TUNE_TOOL, args=_grid.args(bench, part),
               seed=COMMITTED_SEED, sources=sources, experiments=experiments,
               methods=tuple(_grid.methods(bench, part)),
               env=None if _grid.environment(part) == 'fitting' else _grid.environment(part),
               note='Made by the stage grid of xrf_tune.py (the bench in args), which writes into the sub-folder '
                    '%s/ of --out (the committed --out is %s). %s (fitbench.grid), on the committed draws, with '
                    'robust.csv.' % (sub, EQ.rstrip('/'), what))


def _types_run(bench, sources, experiments, part=1):
    """The experiment types' run of a grid part (phase 5): the part's methods by xrf_tune.py's stage 'types'."""
    sub = _grid.types_folder(bench, part)
    tools = {'trend': 'xrf_trend.py (20 series of 10 points per condition)',
             'detect': 'xrf_detect.py (20 replicates of 10 spectra per condition and level)',
             'exafs': 'xrf_exafs.py (20 scans of 80 points per condition; its own seed, 20261203)',
             'xfntr': 'xrf_shootout.py (the XFNTR curves again, the series design alone with --robust, 10 repeats: '
                      'their pulls per point, series_robust.csv; for XFNTR this run supplies the pulls only, its '
                      'other scores are the grid run\'s)'}
    env = _grid.environment(part)
    return Run(id=sub, study='equal_terms', folder=EQ + sub, tool=TUNE_TOOL, args=_grid.types_args(bench, part),
               seed=COMMITTED_SEED, sources=sources, experiments=experiments,
               methods=tuple(_grid.methods(bench, part)), env=None if env == 'fitting' else env,
               note='Made by the stage types of xrf_tune.py (the bench in args), which writes into the sub-folder '
                    '%s/ of --out (the committed --out is %s), one sub-folder per tool: %s. The methods of the '
                    'grid run %s (fitbench.grid.methods), on each experiment type\'s own series%s.'
                    % (sub, EQ.rstrip('/'), '; '.join(tools[t] for t in _grid.types_tools(bench)),
                       _grid.folder(bench, part), '' if env == 'fitting' else
                       ', run with the interpreter of Sherpa\'s own environment, %s' % env))


def _heldout_run(bench, sources, experiments):
    """The recommender's held-out run of a bench (phase 6, fitbench.grid.heldout_args)."""
    sub = _grid.heldout_folder(bench)
    half = ('the synthetic conditions and XFNTR curves held out' if bench == 'synthetic' else
            'the real blanks held out')
    return Run(id=sub, study='equal_terms', folder=EQ + sub, tool=TUNE_TOOL, args=_grid.heldout_args(bench),
               seed=COMMITTED_SEED, sources=sources, experiments=experiments,
               methods=tuple(_grid.heldout_methods(bench)),
               note='Made by the stage grid of xrf_tune.py (the bench in args), which writes into the sub-folder '
                    "%s/ of --out (the committed --out is %s), with the recommender's choices in "
                    "recommend_log.csv. The hybrid recommender beside every engine's base and best variant "
                    "(fitbench.grid.HELDOUT_SIDE; Sherpa's rows are the grid's part 4, in its own environment), "
                    "on %s of the rule table's split only (fitbench.grid.HELDOUT_CONDITIONS), on the committed "
                    'draws, with robust.csv. Read by fitbench.recommend_report, not by the equal-terms page nor the '
                    'rule table.' % (sub, EQ.rstrip('/'), half))


def _heldout_types_run(bench, sources, experiments):
    """The recommender's held-out types run of a bench (phase 6, fitbench.grid.heldout_types_args)."""
    sub = _grid.heldout_types_folder(bench)
    half = ("the held-out half of each types tool's conditions (the trend's tau3x series, the detection limit's "
            "hard and measured, the EXAFS scans cu_1000, zn_300 and zn_3000, the XFNTR curves held out)"
            if bench == 'synthetic' else 'the real blanks held out')
    return Run(id=sub, study='equal_terms', folder=EQ + sub, tool=TUNE_TOOL, args=_grid.heldout_types_args(bench),
               seed=COMMITTED_SEED, sources=sources, experiments=experiments,
               methods=tuple(_grid.heldout_types_methods(bench)),
               note='Made by the stage types of xrf_tune.py (the bench in args), which writes into the sub-folder '
                    "%s/ of --out (the committed --out is %s), one sub-folder per tool, each with the recommender's "
                    "choices in recommend_log.csv. The hybrid recommender (each id on its own type's series only) "
                    "beside every engine's base and best variant of the types sections (fitbench.grid."
                    "HELDOUT_TYPES_SIDE; Sherpa's rows are the types runs' part 4, in its own environment), on %s of "
                    "the rule table's split only (fitbench.grid.HELDOUT_TYPES_CONDITIONS), on the committed draws. "
                    'Read by fitbench.recommend_report, not by the equal-terms page nor the rule table.'
                    % (sub, EQ.rstrip('/'), half))


_SYN_GRID_X = ('time_series', 'single_spectrum', 'xfntr')
_BLANK_GRID_X = ('time_series', 'single_spectrum', 'detection_limit')
# 'xfntr': the synthetic types runs supply XFNTR's pulls per point only (xfntr/series_robust.csv); its other
# scores are the grid runs' (fitbench.paired.with_pulls)
_SYN_TYPES_X = ('time_series', 'detection_limit', 'exafs', 'xfntr')
_BLANK_TYPES_X = ('time_series', 'detection_limit')
GRID_RUNS = (
    _grid_run('synthetic', SYN, _SYN_GRID_X),
    _grid_run('blanks', BLANK, _BLANK_GRID_X),
    _grid_run('synthetic', SYN, _SYN_GRID_X, part=2),
    _grid_run('blanks', BLANK, _BLANK_GRID_X, part=2),
    _grid_run('synthetic', SYN, _SYN_GRID_X, part=3),
    _grid_run('blanks', BLANK, _BLANK_GRID_X, part=3),
    _grid_run('synthetic', SYN, _SYN_GRID_X, part=4),
    _grid_run('blanks', BLANK, _BLANK_GRID_X, part=4),
    # phase 5: the experiment types' own series, one run per grid part and bench (fitbench.grid.types_command)
) + tuple(_types_run(bench, src, x, part) for part in _grid.PARTS
          for bench, src, x in (('synthetic', SYN, _SYN_TYPES_X), ('blanks', BLANK, _BLANK_TYPES_X))) + (
    # phase 6: the recommender on the held-out half of each bench (fitbench.grid.heldout_command)
    _heldout_run('synthetic', SYN, _SYN_GRID_X),
    _heldout_run('blanks', BLANK, _BLANK_GRID_X),
    # the recommender on the held-out half of each types tool (fitbench.grid.heldout_types_command)
    _heldout_types_run('synthetic', SYN, _SYN_TYPES_X),
    _heldout_types_run('blanks', BLANK, _BLANK_TYPES_X),
)
