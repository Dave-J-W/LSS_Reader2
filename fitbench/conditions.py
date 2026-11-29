"""Conditions: the axes crossed for each data source, each with its levels (spec section 4b)."""
from fitbench.registry import ConditionAxis, Level

AXES = (
    ConditionAxis(
        id='signal',
        label='Signal (the line\'s counts)',
        levels=(
            Level('low', 'low: under about 100 counts in the line'),
            Level('mid', 'mid: about 100 to 3000 counts in the line'),
            Level('high', 'high: over about 3000 counts in the line'),
        ),
        note='The line\'s counts run from about 30 to 10^4.'),
    ConditionAxis(
        id='scatter_proximity',
        label='Closeness to the excitation scatter',
        levels=(
            Level('far', 'far from the elastic and Compton peaks, on a flat part of the excitation scatter'),
            Level('near', 'near: within a few FWHM of the elastic or Compton peak, or on a steep rise of the '
                          'excitation scatter'),
            Level('under', 'under: the line sits on the excitation scatter\'s peak or edge'),
        ),
        note='Distance from the elastic and Compton peaks in units of the detector\'s resolution (FWHM), and how '
             'steeply the excitation scatter rises under the line.'),
    ConditionAxis(
        id='family_lines',
        label='Several fluorescence lines of the target',
        levels=(
            Level('single', 'a single line, no other line of the family nearby'),
            Level('family_in_window', 'other lines of the family inside the fit window'),
            Level('family_beside_window', 'other lines of the family just beside the fit window'),
        ),
        note='The target family\'s other lines, for example K-alpha with K-beta, or the L lines.'),
    ConditionAxis(
        id='neighbours',
        label='Lines of other elements',
        levels=(
            Level('none', 'no other element\'s line nearby'),
            Level('nearby_weak', 'a weak line of another element nearby'),
            Level('nearby_strong', 'a strong line of another element nearby'),
            Level('overlapping', 'another element\'s line overlapping the target line'),
        ),
        note='Another element\'s line at a given distance and strength.'),
    ConditionAxis(
        id='detector',
        label='Detector resolution and line shape',
        levels=(
            Level('gaussian', 'Gaussian lines at the stated resolution'),
            Level('tailed', 'lines with low-energy tails'),
            Level('wider_than_resolution', 'lines wider than the stated resolution'),
        )),
    ConditionAxis(
        id='calibration',
        label='Energy calibration error',
        levels=(
            Level('exact', 'exact energy scale'),
            Level('offset_error', 'an offset error in the energy scale'),
            Level('gain_error', 'a gain error in the energy scale'),
        )),
    ConditionAxis(
        id='series',
        label='Series',
        levels=(
            Level('single', 'a single spectrum, no series'),
            Level('stable', 'a series along which the excitation scatter stays the same'),
            Level('changing', 'a series along which the excitation scatter changes'),
        ),
        note='Its length, and whether the excitation scatter stays the same along it. It changes along an XFNTR '
             'curve and an EXAFS scan.'),
)
