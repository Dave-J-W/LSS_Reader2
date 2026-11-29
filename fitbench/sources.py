"""Data sources: where a test's spectra come from, and what the truth is for each (spec section 4a)."""
from fitbench.registry import DataSource

SOURCES = (
    DataSource(
        id='synthetic',
        label='Synthetic end to end',
        truth='Exact: the generator knows every photon.',
        today="The shootout's 43 conditions and 8 XFNTR curves.",
        status='in_repo'),
    DataSource(
        id='blank_synthetic_line',
        label='Real blank with a synthetic line',
        truth='The line is exact; the excitation scatter under it is real.',
        today='The blanks study: 10 public blanks, three beam energies, two detectors.',
        status='in_repo'),
    DataSource(
        id='blank_real_line_shape',
        label='Real blank with a real line shape',
        truth='As for a real blank with a synthetic line, with the line drawn in the shape measured on real lines '
              'of that detector.',
        today='The line-shape study.',
        status='in_repo'),
    DataSource(
        id='real_series_self',
        label='Real series checked against itself',
        truth="No absolute truth: each method is checked against resampled copies of the series' own sum (real "
              'shape, known answer), and methods are compared on the sums.',
        today='The real-series study (private burn series, summary numbers only).',
        status='in_repo'),
    DataSource(
        id='reference_standard',
        label='Reference standard',
        truth='The certified amount of a standard sample: absolute truth.',
        today='None yet (contributions wanted).',
        status='contributions'),
    DataSource(
        id='modelled_scatter',
        label='Modelled excitation scatter',
        truth='Synthetic excitation scatter drawn from a model fitted to one real blank. Its shape is close to '
              "that blank's, its truth is exact, and new draws are unlimited. How far it stays from the real "
              'blank is measured and reported as a floor.',
        today='The excitation scatter models study ("twins" of the clean blanks).',
        status='in_repo'),
)
