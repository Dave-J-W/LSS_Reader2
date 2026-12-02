"""The owner, 2026-11-29: scripts follow the scan's energy for the absorber
factor, as the window's "from E" does: the calibrated foils at every Al
energy (owner, 2026-12-02; was 9.70-10.30 keV), else 50 µm Al per unit at the energy (absorbers.for_energy,
Experiment.absorber_model). A recipe written before, with no absfac=,
remakes with the old default, 50 µm Al at 10 keV."""
import numpy as np
import pytest

from lss_core import absorbers, live
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


def test_for_energy_is_the_windows_rule():
    m, why = absorbers.for_energy(10.0)
    assert m == absorbers.calibrated(10.0) and 'calibrated' in why
    m, why = absorbers.for_energy(10.0, calibrated_foils=False)
    assert m == absorbers.factor_at(10.0)[0] == absorbers.ABSFAC_10KEV
    assert absorbers.for_energy(8.0)[0] == absorbers.calibrated(8.0)            # every Al energy (2026-12-02)
    assert absorbers.for_energy(8.0, calibrated_foils=False)[0] == absorbers.factor_at(8.0)[0]
    assert absorbers.for_energy(30.0)[0] is None                                 # Cu: not known


def test_a_script_cut_uses_the_calibrated_foils_at_10_kev():
    """NX scan 11 is at absorber 12: the calibrated factor 99.72 against the
    nominal 69.93, x1.426 (2026-11-29 audit)."""
    exp = Experiment(SPEC)
    assert exp.absorber_model(11) == absorbers.calibrated(10.0)
    new = exp.cut([11], 'Pix H', (40, 60), points={11: [0]})
    cal = exp.cut([11], 'Pix H', (40, 60), points={11: [0]}, absfac=absorbers.calibrated(10.0))
    old = exp.cut([11], 'Pix H', (40, 60), points={11: [0]}, absfac=absorbers.ABSFAC_10KEV)
    assert np.array_equal(new.cuts[0], cal.cuts[0])
    k = old.cuts[0][:, 1] != 0
    assert np.allclose(new.cuts[0][k, 1] / old.cuts[0][k, 1], absorbers.calibrated(10.0).factor(12) / 1.4247 ** 12)


def test_an_old_recipe_without_absfac_keeps_the_nominal_factor():
    exp = Experiment(SPEC)
    call, res, used, pts = live.remake("cut = exp.cut([11], 'Pix H', (40, 60), points={11: [0]})", [11], exp)
    # such a recipe also predates the budget errors: it remakes with errors='legacy' (live.remake)
    old = exp.cut([11], 'Pix H', (40, 60), points={11: [0]}, absfac=absorbers.ABSFAC_10KEV, errors='legacy')
    assert np.array_equal(res.cuts[0], old.cuts[0])


def test_absorbers_in_at_an_unknown_energy_are_refused(tmp_path):
    import synth
    exp = Experiment(synth.make_dataset(str(tmp_path)))
    n = next(k for k in exp.scans if exp.scans[k].detector == 'Pilatus')
    p = exp.scans[n].parameters
    p['Wavelength'] = 12.39842 / 30.0                    # 30 keV: Cu foils, unit thickness not known
    p['Absorber'] = 3
    with pytest.raises(ValueError, match='absfac='):
        exp.absorber_model(n)
    p['Absorber'] = 0
    assert exp.absorber_model(n) == 1.0
