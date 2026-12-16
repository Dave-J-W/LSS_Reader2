"""Where lines fall on an MCA spectrum: display-only markers for the MCA tab
(#170; F47, I14). Nothing here changes a number the reader computes.

- **An element's fluorescence lines:** Kα and Kβ, or Lα, Lβ1, Lβ2 and Lγ1.
- **Their Si escape peaks** at E − 1.740 keV (``fluorescence.SI_KA_KEV``).
  An escape peak appears when a photon absorbed in the silicon detector
  ejects a Si K electron and the Si Kα photon that follows leaves the
  detector, so the pulse is 1.740 keV short. That happens only above the
  Si K edge (1.839 keV).
- **The elastic and Compton lines** at the beam energy, with their escapes.

The line energies are xraylib's (``LineEnergy``; T. Schoonjans et al.,
Spectrochim. Acta B 66, 776 (2011), https://github.com/tschoonj/xraylib),
version 4.3.0, copied from ``tests/synthetic/data/xrf_tables.json``, the
table the XRF studies (C65-C69) and the synthetic spectra use.
``tests/test_xrf_lines.py`` checks that they are equal. More elements can be
added by running ``tests/tools/xrf_tables.py`` (needs xraylib) and copying
its ``energies`` and ``edge`` here.
"""
import math

from .fluorescence import SI_K_EDGE_KEV, SI_KA_KEV, si_escape_fraction

SOURCE = 'xraylib 4.3.0'
ME_C2_KEV = 510.99895          # electron rest energy, keV (CODATA 2018)
SCATTER_ANGLE_DEG = 90.0       # the detector's scattering angle 2θ: an assumption (see compton_kev)

# 'symbol family': (Z, the family's lowest edge in keV (K, or L3), {line: energy in keV})
TABLE = {
    'Ca K': (20, 4.0381, {'Ka1': 3.6917, 'Ka2': 3.6881, 'Kb1': 4.0127, 'Kb3': 4.0127}),
    'Ti K': (22, 4.9664, {'Ka1': 4.5109, 'Ka2': 4.5049, 'Kb1': 4.9318, 'Kb3': 4.9318}),
    'V K': (23, 5.4651, {'Ka1': 4.9522, 'Ka2': 4.9446, 'Kb1': 5.4273, 'Kb3': 5.4273}),
    'Cr K': (24, 5.9892, {'Ka1': 5.4147, 'Ka2': 5.4055, 'Kb1': 5.9467, 'Kb3': 5.9467}),
    'Mn K': (25, 6.539, {'Ka1': 5.8987, 'Ka2': 5.8876, 'Kb1': 6.4904, 'Kb3': 6.4904}),
    'Fe K': (26, 7.112, {'Ka1': 6.4039, 'Ka2': 6.3909, 'Kb1': 7.058, 'Kb3': 7.058}),
    'Co K': (27, 7.7089, {'Ka1': 6.9303, 'Ka2': 6.9153, 'Kb1': 7.6494, 'Kb3': 7.6494}),
    'Ni K': (28, 8.3328, {'Ka1': 7.4781, 'Ka2': 7.4609, 'Kb1': 8.2647, 'Kb3': 8.2647}),
    'Cu K': (29, 8.9789, {'Ka1': 8.0478, 'Ka2': 8.0279, 'Kb1': 8.9053, 'Kb3': 8.9053}),
    'Zn K': (30, 9.6586, {'Ka1': 8.6389, 'Ka2': 8.6158, 'Kb1': 9.572, 'Kb3': 9.572}),
    'Ga K': (31, 10.3671, {'Ka1': 9.2517, 'Ka2': 9.2248, 'Kb1': 10.2642, 'Kb3': 10.2603, 'Kb2': 10.3663,
                           'Kb2b': 10.3663}),
    'As K': (33, 11.8667, {'Ka1': 10.5436, 'Ka2': 10.5081, 'Kb1': 11.7262, 'Kb3': 11.7203, 'Kb2': 11.8642,
                           'Kb2b': 11.8642}),
    'Se K': (34, 12.6578, {'Ka1': 11.222, 'Ka2': 11.1816, 'Kb1': 12.4959, 'Kb3': 12.4896, 'Kb2': 12.6522,
                           'Kb2b': 12.6522}),
    'Br K': (35, 13.4737, {'Ka1': 11.9238, 'Ka2': 11.8777, 'Kb1': 13.2922, 'Kb3': 13.2844, 'Kb2': 13.4691,
                           'Kb2b': 13.4685}),
    'Rb K': (37, 15.1997, {'Ka1': 13.3953, 'Ka2': 13.3358, 'Kb1': 14.9612, 'Kb3': 14.9523, 'Kb2': 15.1857,
                           'Kb2b': 15.1849}),
    'Sr K': (38, 16.1046, {'Ka1': 14.165, 'Ka2': 14.0978, 'Kb1': 15.8355, 'Kb3': 15.8248, 'Kb2': 16.0847,
                           'Kb2b': 16.0847}),
    'Y K': (39, 17.0384, {'Ka1': 14.9584, 'Ka2': 14.8829, 'Kb1': 16.7381, 'Kb3': 16.726, 'Kb2': 17.0128,
                          'Kb2b': 17.0128}),
    'La L': (57, 5.4827, {'La1': 4.651, 'La2': 4.6342, 'Lb1': 5.0421, 'Lb2': 5.3838, 'Lb15': 5.3838,
                          'Lb3': 5.1429, 'Lb4': 5.0619, 'Lg1': 5.7917, 'Lg3': 6.0749, 'Lg2': 6.0605,
                          'Ll': 4.1214, 'Leta': 4.5293, 'Lb6': 5.2123}),
    'Nd L': (60, 6.2079, {'La1': 5.2302, 'La2': 5.208, 'Lb1': 5.7216, 'Lb2': 6.0904, 'Lb15': 6.0904, 'Lb3': 5.8286,
                          'Lb4': 5.7232, 'Lg1': 6.604, 'Lg3': 6.9014, 'Lg2': 6.8827, 'Ll': 4.6326, 'Leta': 5.1462,
                          'Lb6': 5.8927}),
    'Sm L': (62, 6.7162, {'La1': 5.636, 'La2': 5.6102, 'Lb1': 6.2058, 'Lb2': 6.5872, 'Lb15': 6.5872, 'Lb3': 6.317,
                          'Lb4': 6.1961, 'Lg1': 7.1828, 'Lg3': 7.4894, 'Lg2': 7.4712, 'Ll': 4.9934, 'Leta': 5.589,
                          'Lb6': 6.3705}),
    'Eu L': (63, 6.9769, {'La1': 5.846, 'La2': 5.8163, 'Lb1': 6.4565, 'Lb2': 6.8437, 'Lb15': 6.8437, 'Lb3': 6.5714,
                          'Lb4': 6.4381, 'Lg1': 7.4839, 'Lg3': 7.7954, 'Lg2': 7.7681, 'Ll': 5.1769, 'Leta': 5.8171,
                          'Lb6': 6.6167}),
    'Gd L': (64, 7.2428, {'La1': 6.0576, 'La2': 6.0256, 'Lb1': 6.7131, 'Lb2': 7.1023, 'Lb15': 7.1023,
                          'Lb3': 6.8316, 'Lb4': 6.6873, 'Lg1': 7.7898, 'Lg3': 8.1047, 'Lg2': 8.0871,
                          'Ll': 5.362, 'Leta': 6.0495, 'Lb6': 6.867}),
    'Tb L': (65, 7.514, {'La1': 6.2728, 'La2': 6.239, 'Lb1': 6.9766, 'Lb2': 7.367, 'Lb15': 7.367, 'Lb3': 7.0967,
                         'Lb4': 6.9403, 'Lg1': 8.1046, 'Lg3': 8.423, 'Lg2': 8.3978, 'Ll': 5.5465, 'Leta': 6.2841,
                         'Lb6': 7.1161}),
    'Dy L': (66, 7.7901, {'La1': 6.4952, 'La2': 6.4576, 'Lb1': 7.2481, 'Lb2': 7.6359, 'Lb15': 7.6359, 'Lb3': 7.3702,
                          'Lb4': 7.204, 'Lg1': 8.4264, 'Lg3': 8.7529, 'Lg2': 8.714, 'Ll': 5.7433, 'Leta': 6.5338,
                          'Lb6': 7.3738}),
    'Er L': (68, 8.3579, {'La1': 6.9486, 'La2': 6.9046, 'Lb1': 7.811, 'Lb2': 8.1903, 'Lb15': 8.1812,
                          'Lb3': 7.9395, 'Lb4': 7.7455, 'Lg1': 9.0876, 'Lg3': 9.4313, 'Lg2': 9.3851,
                          'Ll': 6.1514, 'Leta': 7.0578, 'Lb6': 7.9088}),
    'Lu L': (71, 9.2441, {'La1': 7.6556, 'La2': 7.6047, 'Lb1': 8.7092, 'Lb2': 9.0491, 'Lb15': 9.0393,
                          'Lb3': 8.8468, 'Lb4': 8.6069, 'Lg1': 10.1438, 'Lg3': 10.5111, 'Lg2': 10.4603,
                          'Ll': 6.7529, 'Leta': 7.8574, 'Lb6': 8.7379, 'Lb5': 9.2395, 'Lg6': 10.344}),
    'Pb L': (82, 13.0352, {'La1': 10.5512, 'La2': 10.4496, 'Lb1': 12.6144, 'Lb2': 12.6223, 'Lb15': 12.6,
                           'Lb3': 12.7944, 'Lb4': 12.3066, 'Lg1': 14.7648, 'Lg3': 15.2163, 'Lg2': 15.0969,
                           'Ll': 9.1845, 'Leta': 11.3493, 'Lb6': 12.1416, 'Lb5': 13.0147, 'Lg6': 15.1782}),
}

# the markers drawn for a family: (label, the lines it stands for; the marker sits at the first)
GROUPS = {
    'K': (('Kα', ('Ka1', 'Ka2')), ('Kβ', ('Kb1', 'Kb3', 'Kb2', 'Kb2b'))),
    'L': (('Lα', ('La1', 'La2')), ('Lβ1', ('Lb1',)), ('Lβ2', ('Lb2', 'Lb15')), ('Lγ1', ('Lg1',))),
}
_PRETTY = {'a': 'α', 'b': 'β', 'g': 'γ'}

# kinds, in the order their labels are given room when they would overlap
KINDS = ('line', 'elastic', 'compton', 'escape')


def elements():
    """The choices, by atomic number: 'Ca K', ..., 'Pb L'."""
    return sorted(TABLE, key=lambda k: TABLE[k][0])


def pretty(line):
    """'Ka1' -> 'Kα1', 'Lb15' -> 'Lβ15'."""
    return line[0] + _PRETTY.get(line[1:2], line[1:2]) + line[2:] if len(line) > 1 else line


def compton_kev(e0, angle_deg=SCATTER_ANGLE_DEG):
    """Energy (keV) of a photon of ``e0`` keV Compton-scattered through 2θ =
    ``angle_deg`` by a free electron at rest: E0 / (1 + E0/mc² (1 − cos 2θ))
    (A. H. Compton, Phys. Rev. 21, 483 (1923)). The default 90° is an
    assumption: a fluorescence detector in the horizontal plane at right
    angles to the beam, where a horizontally polarised beam scatters least.
    Bound electrons spread the line to lower energies (the Compton profile)."""
    return e0 / (1.0 + e0 / ME_C2_KEV * (1.0 - math.cos(math.radians(angle_deg))))


def escape_kev(e):
    """The Si escape peak of a line at ``e`` keV, or None below the Si K edge."""
    return e - SI_KA_KEV if e > SI_K_EDGE_KEV else None


def markers(element=None, beam_kev=None, angle_deg=SCATTER_ANGLE_DEG, escapes=True, beam_from=''):
    """The markers for ``element`` (a key of ``TABLE``, or None for none) and
    the beam energy ``beam_kev`` (None: unknown, so no elastic and Compton
    lines): a list of dicts with ``energy`` (keV), ``label`` (short, for the
    plot), ``kind`` (one of ``KINDS``) and ``tip`` (the tooltip: the energies
    and where they come from). ``beam_from`` says where the beam energy was
    read, for the tooltips. Escapes follow every line above the Si K edge
    when ``escapes``."""
    out = []

    def add(e, label, kind, tip):
        out.append(dict(energy=float(e), label=label, kind=kind, tip=tip))

    def add_escape(e, of):
        esc = escape_kev(e)
        if escapes and esc is not None and esc > 0:
            add(esc, of + ' esc', 'escape',
                'Si escape peak of %s: %.3f − %.3f = %.3f keV. A photon absorbed in the silicon detector that '
                'ejects a Si K electron loses the Si Kα energy when that Si Kα photon leaves the detector. '
                'Size about %.2f %% of the line (S. J. B. Reed and N. G. Ware, J. Phys. E 5, 582 (1972), with '
                'constants from memory; the detector\'s own fraction may differ).'
                % (of, e, SI_KA_KEV, esc, 100.0 * si_escape_fraction(e)))

    known = beam_kev is not None and beam_kev > 0
    where = (' (%s)' % beam_from) if beam_from else ''
    if element:
        z, edge, energies = TABLE[element]
        symbol, family = element.split()
        if not known:
            state = 'The beam energy is unknown, so whether the beam excites them is not checked.'
        elif beam_kev > edge:
            state = 'Excited: the beam, %.3f keV%s, is above the %s edge, %.3f keV.' % (
                beam_kev, where, 'K' if family == 'K' else 'L3', edge)
        else:
            state = 'Not excited: the beam, %.3f keV%s, is below the %s edge, %.3f keV.' % (
                beam_kev, where, 'K' if family == 'K' else 'L3', edge)
        if family == 'L':
            state += ' Lβ1 and Lγ1 need the beam above the L2 edge.'
        for label, names in GROUPS[family]:
            present = [n for n in names if n in energies]
            if not present:
                continue
            e = energies[present[0]]
            parts = ', '.join('%s %.3f keV' % (pretty(n), energies[n]) for n in present)
            add(e, '%s %s' % (symbol, label), 'line',
                '%s (Z %d) %s: %s (%s). %s' % (symbol, z, label, parts, SOURCE, state))
            add_escape(e, '%s %s' % (symbol, label))
    if known:
        add(beam_kev, 'elastic', 'elastic',
            'Elastic scatter at the beam energy, %.3f keV%s.' % (beam_kev, where))
        add_escape(beam_kev, 'elastic')
        c = compton_kev(beam_kev, angle_deg)
        add(c, 'Compton', 'compton',
            'Compton scatter of the %.3f keV beam through %g° by a free electron at rest: '
            'E0/(1 + E0/mc² (1 − cos 2θ)) = %.3f keV. The angle is an assumption (a detector at right angles '
            'to the beam, in the plane where a horizontally polarised beam scatters least). Bound electrons '
            'spread the line to lower energies.' % (beam_kev, angle_deg, c))
        add_escape(c, 'Compton')
    return out
