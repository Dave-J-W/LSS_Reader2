"""A recipe saved before width law C, or with its switch off, is remade as it was (LSS_Reader2 #739; main man's
condition for the law C pull request, 2026-12-21), and so is one whose preset record has no rate_law (the preset
records the switch only where the law can act; main man, 2026-12-21).

The golden (tests/reference/width_law_old.json) holds the fits of main before the law (with #861 merged), on the
synthetic seven-element file: the Width 'detector' on a series, and one spectrum under the width 'auto' and
'detector'. A recipe without `width_law` and one with `width_law=False` must give those fits. On the PC that made it
they agree to the bit (the censuses of cards s117 and s118 check the same on real scans). Here the golden holds
them as fitted numbers, within rel 1e-7: CI's BLAS is not this PC's, and hard-coded fitted numbers are never held
to the bit on CI (347d0ee7's lesson; CI's first run differed by up to 7.05e-12 relative). #762's start and exact
Jacobian then moved these fits by up to 1.95e-9 relative on CI's runner, the same fits reached by another path to
the minimum, not a change of the law. The test's point, that such a recipe is remade as before the law, is held
exactly where it can be: the recipes without the key, with it off and with a preset record without rate_law
take one code path, so they agree with each other to the bit.

Regenerate only from a tree of main before the law (the golden is main's, not this branch's):

    LSS_UPDATE_WIDTH_LAW_OLD=1 pytest tests/test_width_law_old.py -n0
"""
import copy
import dataclasses
import json
import os

import numpy as np
import pytest

from lss_core import fitlines
from lss_core.experiment import Experiment

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'width_law_old.json')
UPDATE = 'LSS_UPDATE_WIDTH_LAW_OLD'
FITTED_RTOL = 1e-7        # the golden's fitted numbers (the docstring: CI's BLAS, #762's start)
# name: (points in the scan, the width: True the detector's, None 'auto' (one spectrum: the detector's, #334))
CASES = {'series_detector': (3, True), 'one_detector': (1, True), 'one_auto': (1, None)}


def _fits(tmp_path, name, **kw):
    """The case's rows ([I, dI, I_xeray, dI_xeray] per point) and the held FWHM per point, from a recipe's call."""
    from test_fitlines_window import _elements_spec
    npts, det = CASES[name]
    exp = Experiment(_elements_spec(tmp_path / name, npts=npts))
    flu = exp.fluorescence(sorted(exp.scans))
    o = dataclasses.replace(fitlines.DEFAULT_OPTIONS, x_range=(4.6, 5.4))
    flu.fit_lines(o, detector_width=det, **kw)
    rows = np.asarray(flu.rows, float)[:, 3:7]
    fwhm = [p.peaks[flu.lines['j']].fwhm if p is not None and p.peaks else float('nan') for p in flu.lines['each']]
    return rows, np.asarray(fwhm, float)


def test_the_golden_is_regenerated_only_on_request(tmp_path):
    if os.environ.get(UPDATE) != '1':
        pytest.skip('%s=1 regenerates the golden, from a tree of main before the law only' % UPDATE)
    out = {}
    for name in CASES:
        rows, fwhm = _fits(tmp_path, name)            # no width_law: main before the law has no such keyword
        out[name] = dict(rows=[[float(v) for v in r] for r in rows], fwhm=[float(v) for v in fwhm])
    with open(REF, 'w', encoding='utf-8') as f:
        json.dump(out, f, indent=1)
        f.write('\n')


@pytest.mark.parametrize('name', sorted(CASES))
def test_a_recipe_without_width_law_or_with_it_off_is_remade_as_before_the_law(tmp_path, name):
    if os.environ.get(UPDATE) == '1':
        pytest.skip('regenerating the golden')
    with open(REF, encoding='utf-8') as f:
        want = json.load(f)[name]
    rows0, fwhm0 = _fits(tmp_path / 'nokey', name)
    rows1, fwhm1 = _fits(tmp_path / 'off', name, width_law=False)
    assert np.array_equal(rows0, rows1, equal_nan=True) and np.array_equal(fwhm0, fwhm1, equal_nan=True)
    from lss_core import mcapresets
    record = copy.deepcopy(mcapresets.built_in(mcapresets.DEFAULT))
    record['width'].pop('rate_law', None)                  # a preset record saved before the switch
    rows2, fwhm2 = _fits(tmp_path / 'record', name, preset=record)
    assert np.array_equal(rows0, rows2, equal_nan=True) and np.array_equal(fwhm0, fwhm2, equal_nan=True)
    np.testing.assert_allclose(rows0, np.asarray(want['rows'], float), rtol=FITTED_RTOL, atol=0, equal_nan=True)
    np.testing.assert_allclose(fwhm0, np.asarray(want['fwhm'], float), rtol=FITTED_RTOL, atol=0, equal_nan=True)
