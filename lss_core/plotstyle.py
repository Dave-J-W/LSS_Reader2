"""The pure style of the 1D data plots (#465 plan 4; spec Part B): the atlas's look, its line weight a preference.

No Qt and no ``views`` here: scripts import the core, and the burn's figures use this module too (main man,
2026-12-09). ``views.plot`` draws with it and re-exports it.

The widths are module globals that ``set_weight`` recomputes, so they follow the user's preference "Line weight"
(``plot_line_weight``; 1.6 thin, 2.0 default, 2.5, 3.0; owner, 2026-12-09). Read them as attributes of this module
at the moment of drawing (``plotstyle.LINE_LW``), never ``from lss_core.plotstyle import LINE_LW``: that copy would
stay at the weight of the import.
"""
import math

DEFAULT_WEIGHT = 2.0
WEIGHT_MIN, WEIGHT_MAX = 0.5, 5.0

MARKER_MS = 3.4           # points (atlasplot's)
ERROR_ALPHA = 0.75
LOG_CLIP = 1e-3           # on a log axis a bar's lower end stops at y * LOG_CLIP
SCAN_COLOURS = ('#2f6fdf', '#d95f02', '#1b9e77', '#7570b3', '#e7298a', '#66a61e', '#e6ab02', '#a6761d')
ELEMENT_COLOURS = ('#e69f00', '#56b4e9', '#009e73', '#a08c00', '#0072b2', '#d55e00', '#cc79a7')   # the 7 detector elements:
#   Okabe-Ito (a published colour-blind-safe set) without its black, which is the sum's; its yellow darkened to a
#   gold that reads as a thin line on white
SHAPE_COLOURS = ('#4477aa', '#cc3311', '#228833', '#aa3377', '#ee7733')    # fitbench's five candidate shapes (#570,
#   the MCA tab's Alternative fits; shape i of a result's kinds is SHAPE_COLOURS[i]): Paul Tol's bright and vibrant
#   sets, none black (the data are) and none light enough to fade as a thin line on white
PRESET_COLOURS = ('#4477aa', '#cc3311', '#228833', '#aa3377', '#ee7733', '#66ccee', '#009988', '#ee3377')
#   the MCA tab's Compare presets (#636 §4): preset i of a comparison is PRESET_COLOURS[i], the same on every page; Paul
#   Tol's bright and vibrant sets, none black (the data are) and none light enough to fade as a thin line on white; the
#   first five are the Alternative fits' shape colours it replaced; eight, so at most eight presets are compared at once
GREY = '#9aa0a6'          # a curve whose scan is not known
DATASET_COLOURS = ('#1f4e9c', '#c2410c', '#15803d', '#7e22ce', '#be185d', '#4d7c0f', '#a16207', '#0e7490')

# set by set_weight(), below
WEIGHT = DEFAULT_WEIGHT
MARKER_MEW = LINE_LW = ERROR_LW = FIT_LW = CURVE_LW = EMPHASIS_LW = REF_LW = 0.0


def set_weight(w):
    """Set the line weight (clamped to 0.5..5) and with it every width: the line joining a scan's points 0.6 w, error
    bars 0.8 w, marker edge 0.4 w, fit and model lines 1.0 w, the atlas's thin grey curve 0.5 w, emphasised lines
    2.2 w, reference lines (a guide, a limit) 0.9 w."""
    global WEIGHT, MARKER_MEW, LINE_LW, ERROR_LW, FIT_LW, CURVE_LW, EMPHASIS_LW, REF_LW
    w = float(w)
    WEIGHT = min(max(w, WEIGHT_MIN), WEIGHT_MAX) if math.isfinite(w) else DEFAULT_WEIGHT
    MARKER_MEW = 0.4 * WEIGHT
    LINE_LW = 0.6 * WEIGHT
    ERROR_LW = 0.8 * WEIGHT
    FIT_LW = 1.0 * WEIGHT
    CURVE_LW = 0.5 * WEIGHT
    EMPHASIS_LW = 2.2 * WEIGHT
    REF_LW = 0.9 * WEIGHT
    return WEIGHT


def weight():
    """The line weight now."""
    return WEIGHT


def weight_from_prefs(prefs=None):
    """The weight the preferences ask for (``plot_line_weight``, a string such as '2.5'); ``prefs`` as
    ``lss_core.preferences.load()`` gives, read from the preferences file when None. A value that is not a number
    gives the default."""
    if prefs is None:
        from lss_core import preferences
        prefs = preferences.load()
    try:
        w = float(prefs.get('plot_line_weight', DEFAULT_WEIGHT))
        return min(max(w, WEIGHT_MIN), WEIGHT_MAX) if math.isfinite(w) else DEFAULT_WEIGHT
    except (TypeError, ValueError):
        return DEFAULT_WEIGHT


set_weight(DEFAULT_WEIGHT)
