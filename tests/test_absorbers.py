"""Absorber factor per unit from the beam energy (F49; owner, 2026-11-17/18).

50 µm Al per unit at 10 keV and every lower energy; Cu at 30 keV (thickness
not known yet). μ/ρ from the NIST table the owner saved (SRD 126, Al).
"""
import math
import os

import pytest

from lss_core import absorbers as A
from lss_core import absorbers

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_table_rows_are_reproduced_exactly():
    for e, m in A.AL_MU_RHO:
        assert A.al_mu_rho(e) == pytest.approx(m, rel=1e-12)


def test_10_kev_is_the_default_factor():
    assert A.factor_at(10.0)[0] == A.ABSFAC_10KEV == 1.4247
    # 1.239835 A (bu 2026-09-02) is 10.00004 keV: still the 10 keV foil factor
    assert A.factor_at(A.energy_kev(1.239835))[0] == 1.4247
    assert A.energy_kev(1.239840) == pytest.approx(10.0, abs=1e-4)   # 10.000016 keV


def test_factors_at_the_energies_in_use():
    """6.21 and 7.514 keV are in the bu data (#W 1.996518 and 1.650036 A).
    Energies are rounded to 10 eV. Values computed by hand from the rows: exp(mu/rho * 2.699 * 50e-4)."""
    assert A.factor_at(6.0)[0] == 4.7397
    assert A.factor_at(8.0)[0] == 1.9723
    assert A.factor_at(A.energy_kev(1.996518))[0] == 4.0924      # 6.2100 keV
    assert A.factor_at(A.energy_kev(1.650036))[0] == 2.2589      # 7.514 -> 7.51 keV


def test_energies_are_rounded_to_10_ev():
    """The synthetic data's 1.24 A is 9.9987 keV: nominally 10 keV."""
    assert A.factor_at(A.energy_kev(1.24)) == (1.4247, '50 um Al at 10.00 keV (NIST SRD 126)')
    assert A.factor_at(10.004)[0] == 1.4247 and A.factor_at(10.006)[0] == round(A.factor(A.al_mu_rho(10.01)), 4)
    # Al up to 15 keV (owner, 2026-12-11; 10.52 keV from 2026-11-18, 10 keV before): 15.004 rounds to 15.00,
    # 15.006 to 15.01
    assert A.factor_at(10.524)[0] == 1.3565 and A.factor_at(10.526)[0] == round(A.factor(A.al_mu_rho(10.53)), 4)
    assert A.factor_at(15.004)[0] == 1.1133 and A.factor_at(15.006)[0] is None


def test_mu_rho_is_monotone_and_power_law_between_rows():
    es = [5 + 0.05 * k for k in range(101)]
    ms = [A.al_mu_rho(e) for e in es]
    assert all(a > b for a, b in zip(ms, ms[1:]))
    # log-log linear: the midpoint in log E has the geometric mean of the rows
    assert A.al_mu_rho(math.sqrt(6 * 8)) == pytest.approx(math.sqrt(115.3 * 50.33))


@pytest.mark.parametrize('energy', [15.01, 20.0, 25.0])
def test_unknown_foil_above_15_kev_is_not_guessed_in_the_reductions(energy):
    a, why = A.factor_at(energy)
    assert a is None and 'not known' in why


@pytest.mark.parametrize('energy', [10.0515, 10.515])
def test_10_05_and_10_52_kev_are_aluminium(energy):
    """Owner, 2026-11-18 (these were 'not known' before)."""
    a, why = A.factor_at(energy)
    assert a == round(A.factor(A.al_mu_rho(round(energy, 2))), 4) and 'Al' in why


def test_30_kev_is_copper_with_unknown_thickness():
    a, why = A.factor_at(A.energy_kev(0.41328))
    assert a is None and 'Cu' in why


def test_no_energy():
    assert A.factor_at(None) == (None, 'energy not known')
    with pytest.raises(ValueError):
        A.al_mu_rho(1.0)


# --- calibrated foils (owner's data, physics_notes 2026-11-18) -------------

def test_calibrated_foils_reproduce_the_measured_nx_school_steps():
    """NX school 20260923 S6-S9 (tests/test_absorber_steps.py: 0.788, 0.762,
    0.870 of nominal; overlaps at Qz 0.035-0.19) are predicted by the
    calibrated foils, although that day was not in the fit: the clean join
    (S6->S7, Monc/Monp unchanged) within 2 sigma, the two with an S1 change
    within 3 sigma. The nominal factor is more than 10 sigma off each."""
    import math
    f = absorbers.calibrated(10.0)
    measured = {(41, 31): (0.0228871, 2), (31, 24): (0.0639925, 3), (24, 18): (0.1040, 3)}
    for (a, b), (m, k) in measured.items():
        r, e = f.step(a, b, qz=0.1)
        assert abs(math.log(m / r)) < k * e
        assert abs(math.log(m / (absorbers.ABSFAC_10KEV ** -(a - b)))) > 10 * e


def test_calibrated_foils_arithmetic():
    import math
    f = absorbers.Foils()
    mu = absorbers.AL_MU_RHO_10KEV * absorbers.AL_DENSITY * 1e-4
    assert f.thickness(0) == 0 and f.factor(0) == 1.0
    assert f.thickness(41) == pytest.approx(54.7 + 432.1 + 1725.1)        # 101001
    assert f.factor(41) == pytest.approx(math.exp(mu * (54.7 + 432.1 + 1725.1)))
    r, e = f.step(42, 33)                  # 101010 -> 100001: foils 3, 1 in a; 0 in b
    assert r == pytest.approx(math.exp(-mu * (432.1 + 112.2 - 54.7)))
    low = math.sqrt((mu * 0.6) ** 2 + (mu * 0.5) ** 2 + (mu * 0.6) ** 2 + 0.005 ** 2)
    assert e == pytest.approx(low)                                   # run-to-run spreads ⊕ 0.5 %
    assert f.step(42, 33, qz=0.1)[1] == pytest.approx(low)
    assert f.step(42, 33, qz=0.25)[1] == pytest.approx(3.2 * low)    # high-Qz overlap
    assert f.step(20, 20) == (1.0, 0.0)
    with pytest.raises(ValueError):
        f.factor(64)


def test_calibrated_range_and_script_form():
    assert absorbers.calibrated(10.0) == absorbers.Foils()
    # every Al energy (owner, 2026-12-02; was 9.70-10.30 keV): the Al table's 2 keV to 15 keV (2026-12-11)
    for e in (2.0, 6.21, 7.51, 9.66, 9.70, 10.30, 10.31, 10.52, 10.53, 12.0, 15.0):
        assert absorbers.calibrated(e) is not None
    for e in (1.99, 15.01, 30.0, None, 0):
        assert absorbers.calibrated(e) is None
    f = absorbers.calibrated(9.95)
    assert repr(f) == 'absorbers.calibrated(9.95)'
    assert eval(repr(f), {'absorbers': absorbers}) == f
    # μ follows Al's μ/ρ at the energy: 9.95 keV attenuates a little more than 10
    assert f.factor(1) > absorbers.calibrated(10.0).factor(1)


def test_each_measured_foil_is_used_away_from_10_kev():
    """Owner, 2026-12-02: the exact foils (spec master's ABSORBER_RATIOS.md, 389 joins) at every Al energy,
    each foil's own thickness with Al's mu at the energy, not n x 50 um."""
    assert absorbers.CAL_FOILS_UM == (54.7, 112.2, 218.0, 432.1, 862.7, 1725.1)
    f = absorbers.calibrated(7.5)
    assert f.thickness_um == absorbers.CAL_FOILS_UM and f.energy_kev == 7.5
    mu = absorbers.al_mu_rho(7.5) * absorbers.AL_DENSITY * 1e-4         # per µm
    for n, t in ((1, 54.7), (2, 112.2), (3, 54.7 + 112.2), (5, 54.7 + 218.0), (63, sum(absorbers.CAL_FOILS_UM))):
        assert f.factor(n) == pytest.approx(math.exp(mu * t), rel=1e-12)
        assert absorbers.attenuation(absorbers.for_energy(7.5)[0], n) == pytest.approx(math.exp(mu * t), rel=1e-12)


def test_attenuation_is_the_legacy_arithmetic_for_a_number():
    for a, n in ((1.4247, 0), (1.4247, 7), (4.0924, 31), (1.5, 3)):
        assert absorbers.attenuation(a, n) == a ** n
        assert absorbers.attenuation(a, n, 2.0) == a ** (2.0 * n)
    f = absorbers.calibrated(10.0)
    assert absorbers.attenuation(f, 5, 2.0) == f.factor(5) ** 2.0


def test_calibrated_transmission_matches_the_absorber_ratios_table():
    """docs/handoff_out/03-answer/ABSORBER_RATIOS.md, 'Transmission of each
    setting' (T measured), computed there from the same six foils."""
    f = absorbers.calibrated(10.0)
    table = {2: 0.452, 6: 0.09661, 12: 0.01003, 16: 0.002226, 20: 0.0004758, 24: 0.0001045,
             26: 4.723e-05, 30: 1.01e-05, 33: 3.372e-06, 42: 1.054e-07, 52: 2.362e-09}
    for n, t in table.items():
        assert 1 / f.factor(n) == pytest.approx(t, rel=2e-3)



# --- the transmission of a setting (2026-12-11) ---------------------------------------------------------------

def test_transmission_of_abs_52_and_abs_2_at_10_kev():
    mu = absorbers.al_mu_rho(10.0) * absorbers.AL_DENSITY * 1e-4
    r = absorbers.transmission(10.0, 52)
    assert r['foils'] == [4, 16, 32] and r['thickness_um'] == 2805.8
    assert r['transmission'] == pytest.approx(math.exp(-mu * (218.0 + 862.7 + 1725.1)), rel=1e-12)
    assert r['factor'] == pytest.approx(1 / r['transmission'])
    assert r['nominal_transmission'] == pytest.approx(math.exp(-mu * 50 * 52))
    # the spread of foils 4, 16 and 32 in quadrature, with one step's 0.5 %
    assert r['rel_error'] == pytest.approx(math.sqrt((mu * 0.8) ** 2 + (mu * 1.3) ** 2 + (mu * 1.3) ** 2 + 0.005 ** 2))
    assert not r['aluminium_assumed'] and 'calibrated' in r['note']
    two = absorbers.transmission(10.0, 2)
    assert two['foils'] == [2] and round(two['transmission'], 4) == 0.4519
    assert absorbers.transmission(10.0, 0)['transmission'] == 1.0 and absorbers.transmission(10.0, 0)['rel_error'] == 0


def test_transmission_is_always_a_number_and_says_when_aluminium_is_assumed():
    for e in (2.0, 7.5, 12.0, 15.0):
        assert not absorbers.transmission(e, 3)['aluminium_assumed']
    for e in (15.01, 20.0, 30.0, 100.0):
        r = absorbers.transmission(e, 3)
        assert r['aluminium_assumed'] and 0 < r['transmission'] < 1 and 'aluminium assumed' in r['note']
    for e, n in ((1.9, 3), (101.0, 3), (10.0, 64), (10.0, -1)):
        with pytest.raises(ValueError):
            absorbers.transmission(e, n)


def test_the_command_line_and_the_tools_script(capsys):
    import json
    import runpy
    assert absorbers.main(['10', 'abs', '52', 'abs2', '0']) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith('abs 52 at 10.00 keV: foils 4+16+32 in (2805.8 um Al), transmission 2.362e-09 +/- 1.5 %')
    assert out[1].startswith('abs 2 at 10.00 keV') and out[2].startswith('abs 0 at 10.00 keV: foils none in')
    assert out[3].startswith('note: calibrated foils')
    assert absorbers.main(['1.23984', '--angstrom', '3', '--json']) == 0
    r = json.loads(capsys.readouterr().out)
    assert r['energy_kev'] == 10.0 and r['foils'] == [1, 2]
    assert absorbers.main(['7.5']) == 0
    assert len(capsys.readouterr().out.splitlines()) == 65              # every setting, then the note
    assert absorbers.main(['10', '64']) == 2
    assert 'outside 0..63' in capsys.readouterr().err
    tool = runpy.run_path(os.path.join(ROOT, 'tests', 'tools', 'absorber_transmission.py'))
    assert tool['main'](['--energy', '20', '--abs', '52']) == 0
    out = capsys.readouterr().out
    assert out.startswith('abs 52 at 20.00 keV') and 'aluminium assumed' in out
