"""Experiment types: what each kind of measurement needs from a fit, what winning means for it, and which
constraints are appropriate (spec section 5). A method using a constraint outside `appropriate` still runs, but
is marked "not recommended for this type". An empty `appropriate` means no restriction. The reasons for each
`appropriate` set are in `structure` (or `win_condition`)."""
from fitbench.registry import ExperimentType

EXPERIMENTS = (
    ExperimentType(
        id='xfntr',
        label='XFNTR curve (fluorescence against Qz)',
        matters='The shape of the curve; its scale is free.',
        win_condition='Worst point and chi-squared of the shape after one free scale; honest errors per point.',
        structure='A Qz curve: one spectrum per point. The excitation scatter changes along the curve, so no '
                  "background shape is fixed from the sum: the series step ('from_sum') fixes only the line's "
                  'width and centre.',
        appropriate={'series': ('each', 'from_sum'),
                     'background': ('polynomial', 'snip', 'template', 'none')},
        scores=('worst_point', 'shape_chi2', 'pull_sd')),
    ExperimentType(
        id='time_series',
        label='Burn test / time series',
        matters='How the line changes over time.',
        win_condition="Bias and precision of the trend (the rate of the line's change over the series); honest "
                      'pulls of the rate. Scored on a line that decays over a series (tests/tools/xrf_trend.py).',
        structure='A time series: spectra measured one after another. Conditions are stable, so the series step '
                  'is allowed and is a large gain.',
        appropriate={},
        scores=('rate_bias', 'rate_precision', 'rate_pull_sd', 'failure_rate')),
    ExperimentType(
        id='single_spectrum',
        label='Single spectrum / quantification',
        matters='The absolute amount.',
        win_condition='Bias after calibration on a standard; coverage of the stated interval.',
        structure='Single spectra, each fitted on its own: no series step, so the width and line-shape '
                  'assumptions carry the weight.',
        appropriate={'series': ('each',)},
        scores=('bias', 'coverage', 'pull_sd')),
    ExperimentType(
        id='detection_limit',
        label='Detection limit',
        matters='Whether a line is present at all.',
        win_condition='False alarms on blanks at the stated 5 %; detection power at low counts (100 photons, at '
                      'the threshold that gives 5 % false alarms on the blanks); calibrated p-values. Refusals are '
                      'scored as non-detections, not as dropped spectra (tests/tools/xrf_detect.py).',
        structure='Blanks with no line, and spectra with a weak line at low counts.',
        appropriate={'refusal': ('never', 'refuse', 'refuse_not_credible')},
        scores=('false_alarm', 'detection_power', 'calibration', 'failure_rate')),
    ExperimentType(
        id='exafs',
        label='EXAFS in fluorescence (the line against incident energy across an absorption edge)',
        matters='mu(E) and chi(k) after normalisation.',
        win_condition='Fidelity of the edge step and of chi(k); the noise in chi(k). Scored on a synthetic scan '
                      'across a K edge (tests/tools/xrf_exafs.py).',
        structure='An energy scan across an edge: one spectrum per incident energy. The excitation scatter moves '
                  'with the incident energy, so the background is fitted at every point as for XFNTR; the '
                  "line's width stays the same, so the series step ('from_sum') fixes only the line's width "
                  'and centre.',
        appropriate={'series': ('each', 'from_sum'),
                     'background': ('polynomial', 'snip', 'template', 'none')},
        scores=('edge_step_bias', 'chi_rms', 'chi_noise', 'failure_rate')),
)

