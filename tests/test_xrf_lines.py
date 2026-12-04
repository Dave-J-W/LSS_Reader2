"""#170: the MCA line markers' energies (lss_core.fitcore.xrf_lines) against the
tables the XRF studies and the synthetic spectra use, and the escape and
Compton arithmetic."""
import json
import math
import os

import pytest

from lss_core.fitcore import fluorescence, xrf_lines

TABLES = os.path.join(os.path.dirname(__file__), 'synthetic', 'data', 'xrf_tables.json')


def test_the_line_energies_are_the_xrf_tables():
    """Every element, edge and line energy equals the committed xraylib table (xrf_tables.json)."""
    with open(TABLES) as f:
        t = json.load(f)
    assert xrf_lines.SOURCE == 'xraylib ' + t['xraylib']
    assert set(xrf_lines.TABLE) == set(t['lines'])
    for name, (z, edge, energies) in xrf_lines.TABLE.items():
        row = t['lines'][name]
        assert (z, edge, energies) == (row['Z'], row['edge'], row['energies']), name
        assert name.split()[1] == row['family']


def test_zn_at_10_kev():
    """Zn K at a 10 keV beam: the markers sit at the table's energies, the
    escapes 1.740 keV lower, Compton at 90° by E0/(1 + E0/mc²)."""
    m = {d['label']: d for d in xrf_lines.markers('Zn K', 10.0, beam_from='test')}
    assert m['Zn Kα']['energy'] == 8.6389 and m['Zn Kβ']['energy'] == 9.572
    assert m['Zn Kα esc']['energy'] == pytest.approx(8.6389 - 1.740, abs=1e-9)
    assert m['Zn Kβ esc']['energy'] == pytest.approx(9.572 - 1.740, abs=1e-9)
    assert m['elastic']['energy'] == 10.0
    assert m['elastic esc']['energy'] == pytest.approx(8.26, abs=1e-9)    # under Zn Kα (C42)
    c = 10.0 / (1 + 10.0 / 510.99895)
    assert m['Compton']['energy'] == pytest.approx(c, rel=1e-12) and c == pytest.approx(9.8081, abs=1e-4)
    assert m['Compton esc']['energy'] == pytest.approx(c - 1.740, abs=1e-9)
    assert {d['kind'] for d in m.values()} == set(xrf_lines.KINDS)
    assert 'Excited' in m['Zn Kα']['tip'] and '8.616' in m['Zn Kα']['tip'] and 'xraylib 4.3.0' in m['Zn Kα']['tip']
    assert '(test)' in m['elastic']['tip']


def test_l_family_and_states():
    """Pb L: Lα, Lβ1, Lβ2, Lγ1. At 10 keV the L3 edge (13.035 keV) is above the beam: drawn, said not excited."""
    m = {d['label']: d for d in xrf_lines.markers('Pb L', 10.0)}
    assert [k for k in m if m[k]['kind'] == 'line'] == ['Pb Lα', 'Pb Lβ1', 'Pb Lβ2', 'Pb Lγ1']
    assert m['Pb Lα']['energy'] == 10.5512 and m['Pb Lγ1']['energy'] == 14.7648
    assert 'Not excited' in m['Pb Lα']['tip'] and 'L2 edge' in m['Pb Lα']['tip']
    unknown = xrf_lines.markers('Pb L', None)
    assert not any(d['kind'] in ('elastic', 'compton') for d in unknown)      # no beam: no scatter lines
    assert 'unknown' in unknown[0]['tip']


def test_scatter_only_and_none():
    assert xrf_lines.markers(None, None) == []
    kinds = [d['kind'] for d in xrf_lines.markers(None, 12.0)]
    assert kinds == ['elastic', 'escape', 'compton', 'escape']
    assert [d['kind'] for d in xrf_lines.markers(None, 12.0, escapes=False)] == ['elastic', 'compton']


def test_no_escape_below_the_si_k_edge():
    """Ca Kα at 3.69 keV has an escape (above 1.839 keV); a line below the edge has none."""
    assert xrf_lines.escape_kev(1.8) is None
    assert xrf_lines.escape_kev(3.6917) == pytest.approx(3.6917 - fluorescence.SI_KA_KEV)
    assert xrf_lines.compton_kev(10.0, 0.0) == 10.0
    assert xrf_lines.compton_kev(10.0, 180.0) == pytest.approx(10.0 / (1 + 2 * 10.0 / xrf_lines.ME_C2_KEV))
    assert xrf_lines.pretty('Lb15') == 'Lβ15' and xrf_lines.pretty('Ka1') == 'Kα1'
    assert xrf_lines.elements()[0] == 'Ca K' and xrf_lines.elements()[-1] == 'Pb L'
    assert all(math.isfinite(d['energy']) for e in xrf_lines.elements() for d in xrf_lines.markers(e, 20.0))
