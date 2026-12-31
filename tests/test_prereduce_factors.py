"""Pre-reduction stage 2 (#934): one absorber lookup (``absorbers.model_for``) every reduction and the dose take, the
calibrated-foils preference followed by the dose and GID's maps as by everything else, one real/live, and each frame's
factors worked out in one place (``prereduce.frame_factors``). The owner, 2026-12-31: "Let's implement everything
you've just said to me, in a methodical fashion"; decisions become options (the preference is this one's).
"""
import os
import types

import numpy as np
import pytest

from lss_core import absorbers as A
from lss_core import dose, gid, prereduce
from lss_core.experiment import Experiment, _gid_params_of
from lss_core.fitcore import fluorescence as fluo
from lss_core.prereduce import PreReduction as P

SPEC = 'sample_data/NX_school/2026sep/20260923'
needs_nx = pytest.mark.skipif(not os.path.exists(SPEC), reason='NX_school data not present')


def test_one_lookup_gives_each_model_and_says_what_it_does_not_know():
    foils, how = A.model_for(10.0, 3)
    assert foils == A.calibrated(10.0) and how.startswith('calibrated foils')
    al, how = A.model_for(10.0, 3, calibrated_foils=False)
    assert al == A.factor_at(10.0)[0] and '50 um Al' in how                     # the preference off
    assert A.model_for(10.0, 3, absfac=1.3) == (1.3, 'factor 1.3 given')        # a factor given wins
    assert A.model_for(None, 0) == (1.0, 'no absorber')                         # nothing to divide
    model, why = A.model_for(None, 2)
    assert model is None and 'energy' in why                                   # an absorber in, its factor unknown


def test_the_dose_follows_the_calibrated_foils_preference():
    """At 10 keV with 3 units in: the calibrated foils by default (as before), 50 um Al per unit with the preference
    off (before #934 the dose took the calibrated foils whatever the preference)."""
    params = {'Absorber': 3, 'Wavelength': 12.398419843320026 / 10.0}
    on, how_on = dose.absorber_factor(params)
    off, how_off = dose.absorber_factor(params, calibrated_foils=False)
    assert on == pytest.approx(float(A.attenuation(A.calibrated(10.0), 3)), rel=0, abs=0)
    assert off == pytest.approx(float(A.attenuation(A.factor_at(10.0)[0], 3)), rel=0, abs=0)
    assert off < on and 'calibrated foils' in how_on and '50 um Al' in how_off
    assert dose.absorber_factor({'Absorber': 0}) == (1.0, 'no absorber')
    with pytest.raises(dose.DoseError, match='not known'):
        dose.absorber_factor({'Absorber': 2})                                   # no energy, an absorber in


def test_gids_maps_follow_the_preference_and_pre_sets_it():
    f = types.SimpleNamespace(gain=1.0, wavelength=12.398419843320026 / 10.0, absorber=3, scan=1, params={})
    on, _ = gid.frame_scale(f, 'absorbers')
    off, note = gid.frame_scale(f, 'absorbers', calibrated_foils=False)
    assert on == pytest.approx(float(A.attenuation(A.calibrated(10.0), 3)), rel=0, abs=0)
    assert off == pytest.approx(float(A.attenuation(A.factor_at(10.0)[0], 3)), rel=0, abs=0) and '50 um Al' in note
    gp = gid.GIDParams()
    assert gp.calibrated_foils is True
    assert _gid_params_of(gp, P(calibrated_foils=False)).calibrated_foils is False
    assert _gid_params_of(None, P())['calibrated_foils'] is True
    assert P(calibrated_foils=False).gid_params()['calibrated_foils'] is False and 'calibrated_foils' not in \
        P().gid_params()                                                       # the default: the keywords as before


def test_one_real_over_live():
    assert fluo.real_live({'Time': [1.0, 2.0, 1.6]}) == 2.0 / 1.6


@needs_nx
def test_a_frames_factors_are_worked_out_in_one_place():
    exp = Experiment(SPEC)
    f = exp.frames([6])[0]
    for pre in (P(), P(by='Monp'), P(absorbers=False), P(calibrated_foils=False)):
        ff = prereduce.frame_factors(exp, f, pre)
        assert (ff.divisor, ff.gain, ff.absorber) == (f.monitor, exp._scan_gain(6, pre), f.absorber)
        assert ff.absfac == (1.0 if not pre.absorbers else exp.absorber_model(6, pre.calibrated_foils))


@needs_nx
def test_curves_and_reflectivity_take_a_factor_the_object_gives():
    """#934 (found by stage 6's tracing): a factor per unit given in the object reached the cuts but not the curves
    or Reflectivity's rows; every reduction takes it now."""
    exp = Experiment(SPEC)
    plain = exp.curve(6, 'L', 'Pilatus', pre=P())
    given = exp.curve(6, 'L', 'Pilatus', pre=P(absfac=1.2))
    n = exp.scans[6].parameters['Absorber']
    assert np.allclose(given.y / plain.y, float(A.attenuation(1.2, n)) / float(A.attenuation(exp.absorber_model(6), n)))
    r0, r1 = exp.reflectivity([6, 7], pre=P()), exp.reflectivity([6, 7], pre=P(absfac=1.2))
    assert not np.array_equal(r0.per_scan[6][:, 1], r1.per_scan[6][:, 1])
    assert np.array_equal(r0.per_scan[6][:, 0], r1.per_scan[6][:, 0])        # the same Qz, other units


@needs_nx
def test_the_nx_dose_with_the_preference_off():
    """The before and after of OUTPUT_DECISIONS' row (NX at 10 keV; the default, the calibrated foils, unchanged):
    with the preference off a scan's dose takes 50 um Al per unit, so more absorber units read as more photons."""
    exp = Experiment(SPEC)
    on = np.asarray(exp.dose(15).per_point, float).sum()
    off = np.asarray(exp.dose(15, calibrated_foils=False).per_point, float).sum()
    assert off / on == pytest.approx(1.2553, abs=5e-4)                         # #A 8 (measured 2026-12-31)
