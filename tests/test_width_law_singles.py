"""The known-truth check of width law C's single spectra (tests/tools/width_law_singles.py, card s116, #739) runs, and
compares the widths it says it does: under the law the drawn width at the Sum's rate, under today's model 0.12 keV's
at every rate; on the noise-free spectrum the fit at the drawn width reads the truth."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))
import width_law_singles as W                               # noqa: E402

from lss_core.fitcore import fluorescence as F             # noqa: E402


def test_the_check_runs_and_each_fit_holds_its_own_model_s_width(tmp_path):
    rows = W.main(['--repeats', '2', '--jobs', '1', '--truths', 'law', '--levels', 'strong', '--rates', '0.6',
                   '--out', str(tmp_path)])
    by = {r['fit']: r for r in rows}
    assert set(by) == {'today', 'law'} and all(r['n'] == 2 and r['failed'] == 0 for r in rows)
    assert by['law']['fwhm_held'] == pytest.approx(by['law']['fwhm_true'], abs=5e-4)        # the drawn width
    assert by['today']['fwhm_held'] == pytest.approx(F.detector_fwhm(W.CU_KA, 0.12), abs=5e-4)
    assert by['today']['fwhm_held'] < by['law']['fwhm_true']                                 # 0.6 Mcps: wider
    assert abs(by['law']['clean_bias']) < 0.01 < -by['today']['clean_bias']                  # too narrow reads low
    assert (tmp_path / 'results.csv').is_file() and (tmp_path / 'numbers.json').is_file()
