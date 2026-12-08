"""Budget errors are the reduction's default since 2026-11-28 (the owner,
after DATA_NEEDS 17a, #204): the counting part x 1.12 until 2026-12-08, then
x 1.08 plus the excess fraction X = 0.135 % (the owner on #457). A recipe saved
before, which had no errors= because legacy was the default then, still
remakes with legacy errors, so saved results do not turn stale."""
import numpy as np
import pytest

from lss_core import errors as errmod, live
from lss_core.experiment import Experiment

SPEC = 'sample_data/NX_school/2026sep/20260923'


def test_the_default_changes_the_errors_not_the_values():
    exp = Experiment(SPEC)
    leg = exp.reflectivity([6, 7, 8, 9], errors='legacy').ref
    new = exp.reflectivity([6, 7, 8, 9]).ref                     # the default: budget x 1.08 + X 0.135 %
    same = exp.reflectivity([6, 7, 8, 9], errors=errmod.DEFAULT).ref
    assert np.array_equal(new, same)
    assert np.array_equal(new[:, 0], leg[:, 0])
    # R: only the patch weights move. With the fit alone 3e-5 on NX; with the foil prior (the default since
    # 2026-12-02, #395) the errors also set the fit's weight against the foils at the first join: 1.24e-4
    # (1.13e-4 before the flat field was applied exactly, #390, 2026-12-03). The stitched output (the default
    # since #379, 2026-12-03) also merges coinciding points by their inverse variance: 1.55e-4; the averaged
    # chain stays at 1.24e-4. X (#457, 2026-12-08) weights the plateau's bright points down: 4.39e-4 and 2.82e-4
    assert np.max(np.abs(new[:, 1] / leg[:, 1] - 1)) == pytest.approx(4.39e-4, abs=0.1e-4)
    chain = exp.reflectivity([6, 7, 8, 9], output='averaged').ref
    chain_leg = exp.reflectivity([6, 7, 8, 9], errors='legacy', output='averaged').ref
    assert np.max(np.abs(chain[:, 1] / chain_leg[:, 1] - 1)) == pytest.approx(2.82e-4, abs=0.1e-4)
    leg0 = exp.reflectivity([6, 7, 8, 9], errors='legacy', foil_prior=False).ref
    new0 = exp.reflectivity([6, 7, 8, 9], foil_prior=False).ref
    assert np.max(np.abs(new0[:, 1] / leg0[:, 1] - 1)) < 5e-4                # 3.58e-4 (< 1e-4 before #457)
    r = new[:, 2] / leg[:, 2]
    # sigma: a median +7 % on NX (+11 % with 1.12 alone, before #457); most on the plateau's bright points (X)
    assert 1.06 < np.median(r) < 1.09 and r.min() > 1.0 and r.max() < 1.4      # 1.34 on the plateau


def test_an_old_recipe_without_errors_remakes_with_legacy():
    exp = Experiment(SPEC)
    call, res, used, pts = live.remake('ref = exp.reflectivity([6, 7, 8, 9])\nref.save(\'x\')', [6, 7, 8, 9], exp)
    assert np.array_equal(res.ref, exp.reflectivity([6, 7, 8, 9], errors='legacy').ref)
    call, res2, used, pts = live.remake("ref = exp.reflectivity([6, 7, 8, 9], %s)\nref.save('x')"
                                        % errmod.script_kw(errmod.DEFAULT), [6, 7, 8, 9], exp)
    assert np.array_equal(res2.ref, exp.reflectivity([6, 7, 8, 9]).ref)
