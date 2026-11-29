"""Choices: the assumptions and constraints a method makes, each a separate choice whose help or harm the bench
measures (spec section 6b). A method is an engine plus one option for every choice (None where it does not
apply)."""
from fitbench.registry import Choice, Option

CHOICES = (
    Choice(
        id='window',
        label='Fit window',
        options=(
            Option('box', 'the main line plus or minus a few FWHM'),
            Option('lines_1kev', "the target's lines plus or minus 1 keV"),
            Option('full', 'the full-spectrum fit range: 1.5 keV below the lowest line to 0.6 keV above the beam'),
        )),
    Choice(
        id='background',
        label='Background',
        options=(
            Option('polynomial', 'a polynomial', 'fitted with the line'),
            Option('snip', 'a SNIP strip', 'a SNIP strip of a stated width, subtracted, not fitted'),
            Option('template', 'a measured blank as template',
                   "a contributor's measured blank used as the shape of the excitation scatter, its amplitude "
                   'fitted'),
            Option('none', 'no background'),
            Option('free_continuum', 'a continuum whose amplitude is fitted'),
        )),
    Choice(
        id='lines',
        label='Lines modelled',
        options=(
            Option('main', 'the main line only'),
            Option('family', 'the whole family at tabulated ratios'),
            Option('all_elements', 'every element present'),
        )),
    Choice(
        id='shape',
        label='Line shape',
        options=(
            Option('gaussian', 'Gaussian'),
            Option('tails', 'Gaussian with tails', 'low-energy tail and step terms, as in PyMca'),
            Option('measured', "the detector's measured line shape"),
        )),
    Choice(
        id='width',
        label='Line width',
        options=(
            Option('free', 'free'),
            Option('fixed_resolution', 'fixed at the stated resolution'),
        ),
        note="A width free but taken from the series' sum is the series step (series = from_sum)."),
    Choice(
        id='calibration',
        label='Centre and energy scale',
        options=(
            Option('free_centre', 'the line centre free'),
            Option('fixed', 'centre and energy scale fixed at the stated calibration'),
            Option('refined', 'the energy scale (offset and gain) refined in the fit'),
        )),
    Choice(
        id='escape',
        label='Escape peaks',
        options=(
            Option('ignore', 'ignored'),
            Option('strip', 'stripped from the spectrum before the fit'),
            Option('model', 'modelled in the fit'),
        )),
    Choice(
        id='statistics',
        label='Statistics',
        options=(
            Option('unweighted', 'unweighted least squares'),
            Option('data_weights', 'least squares with weights from the data', 'weights 1/counts'),
            Option('poisson', 'Poisson likelihood', 'the Cash statistic; right at low counts'),
            Option('model_weights', 'least squares with weights from a first fit\'s model',
                   'weights 1/(model counts) from a first pass: close to the Poisson likelihood, not the same'),
            Option('wstat', 'W statistic against a measured background',
                   'Poisson likelihood with a separately measured background spectrum (a blank)'),
        )),
    Choice(
        id='series',
        label='Series',
        options=(
            Option('each', 'each spectrum fitted alone'),
            Option('from_sum', 'the series step',
                   "fit the series' sum first to fix the line shapes, then each spectrum with only the amplitudes "
                   'free'),
            Option('joint', 'a joint fit of the whole series'),
        )),
    Choice(
        id='error',
        label='Error on the line area',
        options=(
            Option('fit', 'from the fit', "the fit's covariance matrix"),
            Option('sqrt_counts', 'the square root of the counts'),
            Option('profile', 'profile likelihood'),
            Option('posterior', 'from the posterior', 'a Bayesian fit sampling the full posterior of the area'),
            Option('bootstrap', 'bootstrap'),
            Option('none', 'no error stated', 'the method gives an area without an error'),
        )),
    Choice(
        id='refusal',
        label='Refusal',
        options=(
            Option('never', 'never refuse'),
            Option('refuse', 'refuse a fit that cannot be made', 'refusals are also scored as wrong answers'),
            Option('refuse_not_credible', "refuse the whole series when the sum's line cannot be the element's",
                   "its width outside 0.5 to 2.5 times the detector's, or its centre off by more than half a FWHM; "
                   'also refuses a fit that cannot be made'),
        )),
)
