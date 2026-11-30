"""A condition's levels on the condition axes, told from its row of the run's conditions.csv.

    levels(run, condition_row) -> {axis id: level id}

Two kinds of row are known: the synthetic spectra's (xrf_shootout.py and xrf_tune.py on the synthetic bench:
columns factor, target, describe, line_kev, fwhm_kev, series, beam_kev ...) and the real blanks' with a synthetic
line (xrf_blanks.py and xrf_tune.py on the blanks bench: columns blank, readout, beam_kev, target, line_kev,
fwhm_kev, photons, tail, shelf, angle ...). A level that cannot be told from the row is 'unknown', never guessed.
An XFNTR curve has no row: `curve` gives its levels.

    type_levels(kind, condition, row=None) -> {axis id: level id}   a trend's or a detection limit's condition

**The experiment types' conditions** (``type_levels``; phase 6 backlog). The trend's and the detection limit's
tools name their conditions after a base condition of the bench's grid: a trend ``<base>|tau1x`` or ``|tau3x`` (the
base a synthetic condition, smooth, hard, counts_300; on the real blanks ``<blank>|<line>|<background>|<ratio>``,
the grid's condition whose line holds N0 photons; counts_300 is counts_1000's spectrum, xrf_trend.SYNTHETIC), a
detection limit ``<base>`` (synthetic) or
``<blank>|<line>|<background>`` (every grid condition ``<blank>|<line>|<background>|<ratio>`` shares its blank,
line and background; the first in the run's order is taken, their levels differing only in the signal). Each gets
its base's levels, from the base's row of the committed conditions.csv of the bench's first grid run (``base_row``),
except the signal:

- a trend's signal is the line's mean photons over the series' points, N0 x mean(exp(-t / tau)) over t = 0 ...
  points - 1 (``trend_photons``, from the trend's own conditions.csv row: n0, tau, points). The mean, not N(0):
  the series is fitted as a whole, and its spectra hold that many photons on average; on the bench's trends the two
  give the same level (N0 1000: means 664 with tau 1x and 865 with 3x; counts_300: 199 and 259; the blanks'
  N0 3000: 1993 and 2594; all middling);
- a detection limit's signal is that of the line its power is scored at, ``DETECT_PHOTONS`` (100 photons,
  fitbench.paired.POWER_PHOTONS; a test holds them equal): middling.

A name whose base has no row, or another kind, is all unknown."""
import csv
import math
import re
from functools import lru_cache

from fitbench import ROOT

UNKNOWN = 'unknown'
AXES = ('signal', 'scatter_proximity', 'family_lines', 'neighbours', 'detector', 'calibration', 'series')

LOW_BELOW = 100       # low < 100 <= mid <= 3000 < high (the line's photons)
HIGH_ABOVE = 3000
FAR_ABOVE = 5         # far > 5 FWHM >= near > 2 FWHM >= under (the line's distance from the Compton peak)
UNDER_AT_MOST = 2
ELECTRON_KEV = 511.0
HARD = 'the hard case'    # a synthetic condition described as a change of the condition 'hard'

_NUMBER = r'(\d+(?:\.\d+)?(?:e\d+)?)'


def _float(row, key):
    try:
        return float(row[key])
    except (KeyError, TypeError, ValueError):
        return None


def _all_unknown():
    return {a: UNKNOWN for a in AXES}


# ---- the shared rules -----------------------------------------------------------------------------------------

def signal_level(photons):
    if photons is None:
        return UNKNOWN
    if photons < LOW_BELOW:
        return 'low'
    return 'mid' if photons <= HIGH_ABOVE else 'high'


def compton_kev(beam_kev, angle_deg=90.0):
    return beam_kev / (1 + beam_kev / ELECTRON_KEV * (1 - math.cos(math.radians(angle_deg))))


def scatter_proximity(row):
    """The line's distance from the Compton peak in FWHM (90 degrees unless the row gives `angle`).

    Provisional (phase 2 review): it measures from the Compton peak's centre and ignores the peak's own width,
    so the shootout's hard case (on the Compton peak's low tail) comes out far. Backlog."""
    line, beam, fwhm = _float(row, 'line_kev'), _float(row, 'beam_kev'), _float(row, 'fwhm_kev')
    if line is None or beam is None or not fwhm:
        return UNKNOWN
    angle = _float(row, 'angle')
    d = abs(compton_kev(beam, 90.0 if angle is None else angle) - line) / fwhm
    if d > FAR_ABOVE:
        return 'far'
    return 'near' if d > UNDER_AT_MOST else 'under'


# ---- synthetic spectra (xrf_shootout.py) ---------------------------------------------------------------------

@lru_cache(maxsize=None)
def _definitions():
    """Every synthetic condition's describe text, over the committed runs: {condition: {describe, ...}}."""
    from fitbench.runs import RUNS
    out = {}
    for r in RUNS:
        p = ROOT / r.folder / 'conditions.csv'
        if not p.exists():
            continue
        with open(p, encoding='utf-8', newline='') as f:
            for row in csv.DictReader(f):
                if 'describe' in row:
                    out.setdefault(row['condition'], set()).add(row['describe'])
    return out


def _hard_describe():
    """The describe text of the condition 'hard', if the committed runs agree on one."""
    d = _definitions().get('hard', set())
    return next(iter(d)) if len(d) == 1 else None


def _photons_in(describe, target):
    """The target's photons as the describe text states them ('Zn 1e3 on ...', 'Er L lines (...) 1e3 ...');
    None unless exactly one value is stated."""
    el = re.escape(target.split()[0]) if target else ''
    if not el:
        return None
    found = {float(m) for m in re.findall(r'(?<![A-Za-z])%s(?: [KLM] lines(?: \([^)]*\))?)? %s(?![\w.])'
                                          % (el, _NUMBER), describe)}
    return found.pop() if len(found) == 1 else None


def _synthetic_photons(row):
    m = re.fullmatch(r'counts_(\d+)', row.get('condition', ''))
    if m:
        return float(m.group(1))
    describe, target = row.get('describe', ''), row.get('target', '')
    n = _photons_in(describe, target)
    if n is None and describe.startswith(HARD):
        hard = _hard_describe()
        n = _photons_in(hard, target) if hard else None
    return n


def _synthetic_family(row):
    target, describe = row.get('target', ''), row.get('describe', '')
    if target.endswith((' L', ' M')) and ' lines' in describe:
        return 'family_in_window'
    return UNKNOWN


def _synthetic_neighbours(row):
    factor, describe = row.get('factor', ''), row.get('describe', '')
    if factor != 'overlap':
        return 'none'           # the synthetic spectra hold only the lines their description names
    if re.search(r'\([^)]* keV (?:under|on) [^)]*\)', describe):
        return 'overlapping'
    target = row.get('target', '').split()[0] if row.get('target') else ''
    m = re.search(r'%s %s beside [A-Z][a-z]? %s' % (re.escape(target), _NUMBER, _NUMBER), describe)
    if m:
        return 'nearby_strong' if float(m.group(2)) >= float(m.group(1)) else 'nearby_weak'
    return UNKNOWN              # e.g. 'with Cu at 0.3 x Zn': nearby or overlapping is not said


def _synthetic_detector(row):
    describe = row.get('describe', '')
    if 'ideal detector' in describe:
        return 'gaussian'
    texts = [describe]
    if describe.startswith(HARD) and _hard_describe():
        texts.append(_hard_describe())
    if any(re.search(r'\btail \d', t) for t in texts):
        return 'tailed'
    return UNKNOWN


def _synthetic_calibration(row):
    factor, describe = row.get('factor', ''), row.get('describe', '')
    if factor == 'calibration':
        if 'calibration offset' in describe:
            return 'offset_error'
        if 'calibration gain' in describe:
            return 'gain_error'
        return UNKNOWN
    return 'exact' if factor else UNKNOWN    # a synthetic spectrum's energy scale is exact unless changed


def _synthetic_series(row):
    n = _float(row, 'series')
    if n is None:
        return UNKNOWN
    return 'single' if n == 1 else 'stable'


def _synthetic(row):
    return {
        'signal': signal_level(_synthetic_photons(row)),
        'scatter_proximity': scatter_proximity(row),
        'family_lines': _synthetic_family(row),
        'neighbours': _synthetic_neighbours(row),
        'detector': _synthetic_detector(row),
        'calibration': _synthetic_calibration(row),
        'series': _synthetic_series(row),
    }


# ---- real blanks with a synthetic line (xrf_blanks.py) -------------------------------------------------------

def _blank_detector(row):
    if row.get('line_shape') == 'gaussian':
        return 'gaussian'
    tail, shelf = _float(row, 'tail'), _float(row, 'shelf')
    if tail is None or shelf is None:
        return UNKNOWN
    return 'tailed' if tail > 0 or shelf > 0 else 'gaussian'


def _blank(row):
    out = _all_unknown()
    out.update({
        'signal': signal_level(_float(row, 'photons')),
        'scatter_proximity': scatter_proximity(row),
        'detector': _blank_detector(row),
        'series': 'stable',     # xrf_blanks.py draws series of 10 spectra of one condition
    })
    # family lines, other elements' lines and the calibration's error are those of the real blank: not in the row
    return out


# ---- entry points ---------------------------------------------------------------------------------------------

def levels(run, condition_row):
    """{axis id: level id} for a row of the run's conditions.csv."""
    row = dict(condition_row or {})
    if 'describe' in row:
        return _synthetic(row)
    if 'blank' in row:
        return _blank(row)
    out = _all_unknown()
    out['scatter_proximity'] = scatter_proximity(row)
    return out


def curve(run, name, experiment):
    """The levels of a series that has no conditions row: an XFNTR curve changes along its points; anything
    else (a real series) is unknown."""
    out = _all_unknown()
    if experiment == 'xfntr':
        out['series'] = 'changing'
    return out


# ---- the experiment types' conditions (trend, detection limit) ---------------------------------------------------

DETECT_PHOTONS = 100.0    # the detection limit's power is scored at this line (fitbench.paired.POWER_PHOTONS)
TYPE_TOOLS = ('trend', 'detect')


@lru_cache(maxsize=None)
def _grid_rows(bench):
    """[conditions.csv row] of the bench's first grid run (fitbench.grid.folder(bench)), in its order."""
    from fitbench import grid
    p = ROOT / 'docs/studies/fitbench/equal_terms' / grid.folder(bench) / 'conditions.csv'
    if not p.exists():
        return ()
    with open(p, encoding='utf-8', newline='') as f:
        return tuple(csv.DictReader(f))


def _bench(condition):
    return 'blanks' if str(condition).count('|') >= 2 else 'synthetic'


@lru_cache(maxsize=None)
def _trend_spectra():
    """{trend base: the shootout condition whose spectrum it is}: tests/tools/xrf_trend.py's ``SYNTHETIC``, read from
    its source (``ast``; the tool imports numpy), so counts_300 is counts_1000's spectrum."""
    import ast
    tree = ast.parse((ROOT / 'tests/tools/xrf_trend.py').read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == 'SYNTHETIC' for t in node.targets):
            return {k: v[0] for k, v in ast.literal_eval(node.value).items()}
    return {}


def base_of(kind, condition):
    """The base condition's name of a trend's or a detection limit's condition (a prefix for the blanks'
    detection limit, ``<blank>|<line>|<background>``), or None for another kind. A synthetic trend's base is the
    shootout condition whose spectrum it draws (xrf_trend.SYNTHETIC: counts_300 is counts_1000's)."""
    c = str(condition)
    if kind == 'trend':
        head, sep, tail = c.rpartition('|')
        if not (sep and tail.startswith('tau')):
            return None
        return head if _bench(head + '|x') == 'blanks' else _trend_spectra().get(head, head)
    if kind == 'detect':
        return c
    return None


def base_row(kind, condition):
    """The base's conditions.csv row of the bench's first grid run (``base_of``), or None."""
    base = base_of(kind, condition)
    if base is None:
        return None
    rows = _grid_rows(_bench(condition))
    exact = next((r for r in rows if r.get('condition') == base), None)
    if exact is not None or kind != 'detect' or _bench(condition) != 'blanks':
        return exact
    return next((r for r in rows if r.get('condition', '').startswith(base + '|')), None)


def trend_photons(row):
    """A trend's mean line photons over its points: N0 x mean(exp(-t / tau)), t = 0 ... points - 1; None without
    n0, tau or points in ``row``."""
    n0, tau, pts = _float(row or {}, 'n0'), _float(row or {}, 'tau'), _float(row or {}, 'points')
    if n0 is None or not tau or not pts or pts < 1:
        return None
    n = int(pts)
    return n0 * sum(math.exp(-t / tau) for t in range(n)) / n


def type_levels(kind, condition, row=None):
    """{axis: level} of an experiment types' condition (the module's docstring): its base's levels, the signal the
    trend's mean photons (``row``: the trend's own conditions.csv row) or the detection limit's scored line."""
    if kind not in TYPE_TOOLS:
        return _all_unknown()
    base = base_row(kind, condition)
    if base is None:
        return _all_unknown()
    out = levels(None, base)
    if kind == 'trend':
        out['signal'] = signal_level(trend_photons(row))
    else:
        out['signal'] = signal_level(DETECT_PHOTONS)
    return out
