# tests/test_fitbench_entries_a.py
from fitbench import sources, conditions, experiments, choices
from fitbench import registry as R

SOURCE_IDS = ('synthetic', 'blank_synthetic_line', 'blank_real_line_shape', 'real_series_self',
              'reference_standard', 'modelled_scatter')
AXIS_IDS = ('signal', 'scatter_proximity', 'family_lines', 'neighbours', 'detector', 'calibration', 'series')
TYPE_IDS = ('xfntr', 'time_series', 'single_spectrum', 'detection_limit', 'exafs')
CHOICE_OPTIONS = {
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
    'refusal': ('never', 'refuse', 'refuse_not_credible'),
}


def test_the_ids_are_the_agreed_ones():
    assert tuple(s.id for s in sources.SOURCES) == SOURCE_IDS
    assert tuple(a.id for a in conditions.AXES) == AXIS_IDS
    assert tuple(x.id for x in experiments.EXPERIMENTS) == TYPE_IDS
    assert {c.id: tuple(o.id for o in c.options) for c in choices.CHOICES} == CHOICE_OPTIONS


def test_entries_have_plain_labels():
    import re
    for entry in sources.SOURCES + conditions.AXES + experiments.EXPERIMENTS + choices.CHOICES:
        assert entry.label and not re.search(r'\b[SCF]\d{1,3}\b', entry.label), entry.id
        low = entry.label.lower()
        assert 'scatter' not in low or 'excitation scatter' in low, entry.id


def test_experiment_types_use_known_scores_and_choices():
    reg = R.Registry(sources.SOURCES, conditions.AXES, experiments.EXPERIMENTS, choices.CHOICES, (), (), ())
    assert reg.validate() == []
    for x in experiments.EXPERIMENTS:
        assert x.win_condition and x.structure and x.scores
