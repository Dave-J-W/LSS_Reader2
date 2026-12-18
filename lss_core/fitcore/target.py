"""Target: the line's element and family, chosen once (LSS_Reader2 #738, the MCA tab's Fit setup; step 1 of #739's
one-engine plan, A2).

Without it every fit path guesses the family on its own, each from its own clue:

- the noise mask (``fluorescence.measure_run_noise``: the family's lines are left out where the detector's width is
  measured from the elastic) and the family's lines at the window's edge (#365): ``fluorescence.guess_family``, from
  the line asked for and the beam;
- the edge of the scatter gate (``mcaelements_fit.line_model``) and of the scan's own escape scale
  (``fitlines.scan_escape``): ``mcaelements_fit.edge_crossed``, from the window and the beams;
- the Fit check's partner line (Kβ or Lβ1): ``fluorescence.partner_line``, from the line fitted.

Two families' main lines lie within those guesses' tolerances of each other (Co Kα1 6.9303 keV and Er Lα1 6.9486 keV;
As Kα1 and Pb Lα1 above Pb's L3 edge), and the paths can disagree. The owner, 2026-12-17 (B's spec,
docs/superpowers/specs/2026-12-17-mca-fit-setup-design.md, "Precedence" 1): "Target fixes the element and family for
every fit path, replacing the three guesses. The data checks still run: if the scan never crosses the chosen edge, or
the main line falls outside the window, the model line and the part say so. The fit is not refused."

A family is a key of the line table, ``FAMILIES`` ('Cu K', 'Nd L': the 27 of ``xrf_lines.TABLE``, which
``data/family_lines.json`` and the EXAFS view's edge table share). An L family is one family: its L3, L2 and L1
subshells are not in the line table apart. With Target given, a path takes the family's numbers from here and calls
none of the guesses; without it, each guesses as before, with the same numbers. Only the standard library.
"""
from . import xrf_lines

# Lanthanide L3 edges with their La1 (keV; X-ray data booklet, tables 1-1 and 1-2), put over the line table's for these
# five (the same edges within 0.1 eV, La1 within 0.3 eV): the EXAFS view's own numbers since #548
# (``lss_core.exafs.edge_table`` reads them here), so that a Target gives the edge the guess gave
BOOKLET_L3 = {'Nd L': (6.208, 5.2302), 'Sm L': (6.7162, 5.6361), 'Eu L': (6.9769, 5.8457), 'Tb L': (7.514, 6.2728),
              'Dy L': (7.7901, 6.4952)}
FAMILIES = tuple(sorted(xrf_lines.TABLE))
BELOW_MARGIN_KEV = 0.03     # keV: a point is below the edge when its beam is this far below it (mcaelements_fit's)


def edge_table():
    """{family: (its K or L3 edge, its main line Ka1 or La1), keV}: the line table's families, with ``BOOKLET_L3``
    over them."""
    edges = {k: (v[1], v[2].get('Ka1', v[2].get('La1'))) for k, v in xrf_lines.TABLE.items()}
    edges.update(BOOKLET_L3)
    return edges


def known(family):
    """Whether ``family`` is a key of the line table (``FAMILIES``)."""
    return isinstance(family, str) and family in xrf_lines.TABLE


def _check(family):
    if not known(family):
        raise ValueError('Target %r: not a family of the line table (%s)' % (family, ', '.join(FAMILIES)))
    return family


def edge(family):
    """(edge keV, main line keV) of ``family``, as ``edge_table`` gives them."""
    return edge_table()[_check(family)]


def partner(family):
    """``fluorescence.partner_line``'s dict for ``family``, from the line table: element ('Zn K'), family ('K' or
    'L'), main ('Kα' or 'Lα'), main_kev, partner ('Kβ' or 'Lβ1'), partner_kev (the strongest components Ka1, Kb1,
    La1, Lb1). None where the table lacks either line."""
    lines = xrf_lines.TABLE[_check(family)][2]
    fam = family.split()[-1]
    main, other = ('Ka1', 'Kb1') if fam == 'K' else ('La1', 'Lb1')
    if main not in lines or other not in lines:
        return None
    return dict(element=family, family=fam, main='Kα' if fam == 'K' else 'Lα', main_kev=lines[main],
                partner='Kβ' if fam == 'K' else 'Lβ1', partner_kev=lines[other])


def _kev(beams):
    """The finite beam energies of ``beams`` (keV; one number or several) as floats; values of 200 or more are
    left out (eV, not keV: ``presets.to_options`` takes no family guess from them either)."""
    if beams is None:
        return []
    try:
        vals = list(beams)
    except TypeError:
        vals = [beams]
    out = []
    for v in vals:
        try:
            f = float(v)
        except (TypeError, ValueError):
            continue
        if f == f and abs(f) != float('inf') and f < 200.0:
            out.append(f)
    return out


def crossed(beams, family, margin=BELOW_MARGIN_KEV):
    """(family, edge keV, main line keV), ``mcaelements_fit.edge_crossed``'s answer for ``family`` alone, where the
    scan ``beams`` (keV) crosses its edge: a point more than ``margin`` below it and a point above it; else None.
    Beams that are not finite, or not in keV, are left out (``_kev``)."""
    e, line = edge(family)
    b = _kev(beams)
    if not b:
        return None
    if min(b) < e - margin and max(b) > e:
        return family, float(e), float(line)
    return None


def checks(family, beams=None, window=None):
    """The data checks Target keeps (the spec's precedence 1): words where the scan never crosses the family's edge
    (``beams``, keV; nothing is said without them) or its main line lies outside ``window`` ((lo, hi) keV; nothing
    without one). The fit goes on with the family either way."""
    e, line = edge(family)
    words = []
    b = _kev(beams)
    if b and crossed(b, family) is None:
        where = ('every point is above it' if min(b) >= e - BELOW_MARGIN_KEV else
                 'every point is below it' if max(b) <= e else 'no point is far enough below it')
        words.append("Target %s: the scan does not cross its %s edge (%.4g keV; %s)"
                     % (family, 'K' if family.endswith(' K') else 'L3', e, where))
    if window is not None and not min(window) <= line <= max(window):
        words.append('Target %s: its main line (%.4g keV) lies outside the window (%.4g to %.4g keV)'
                     % (family, line, min(window), max(window)))
    return words


def describe(asked, fitted=None):
    """The model line's words for Target (B's spec: "Target Nd L3 (asked) · fitted with family guessed: Nd L"):
    ``asked`` is the pinned family, or None from file; ``fitted`` the family a fit path took (None: none known)."""
    if asked:
        if fitted in (None, asked):
            return 'Target %s (asked)' % asked
        return 'Target %s (asked) · fitted with family %s' % (asked, fitted)
    if fitted:
        return 'Target from file · fitted with family guessed: %s' % fitted
    return 'Target from file · no family guessed'
