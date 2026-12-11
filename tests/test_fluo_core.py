"""The core pieces of the experiment layout's Fluorescence (#399 part 2): Experiment.exafs and its default box, saved
and remade as the workbook kind 'exafs'; the fluorescence burn (burn.from_line, Experiment.burn_fluorescence) and its
routing ('burn-fluo'); compare.normalise_at. Synthetic data only: NX school has no MCA."""
import os

import numpy as np
import pytest

import synth
from lss_core import exafs as ex
from lss_core import live, workbook
from lss_core.experiment import Experiment


def _escan_run(tmp_path):
    from synthetic import beamtime as bt
    m = bt.make_beamtime(str(tmp_path / 'bt'), 'small', seed=0, kinds=['escan'])
    d = m.get('escan')                         # the DataSet (Manifest.run would evaluate its call)
    return Experiment(m.spec_path(d)), list(d.scans)


def _one_scan(tmp_path, command, name='e'):
    rows = np.column_stack([np.linspace(8.9, 9.1, 5), np.zeros(5), np.ones(5), np.full(5, 1e5)])
    return Experiment(synth.write_spec(str(tmp_path / name), [synth.spec_scan(1, name, ['en', 'L', 'Seconds', 'Monc'],
                                                                               rows, command=command, image=False)]))


def test_default_box_is_the_edge_line_plus_minus_0275(tmp_path):
    exp = _one_scan(tmp_path, 'escan 8.979 8.9 9.1 4 1')
    found = ex.edge_line(8.979)
    assert found is not None
    assert ex.scan_start_kev(exp, 1) == 8.979 and ex._scan_edge(exp, 1) == found[1]
    assert ex.default_box(exp, [1]) == pytest.approx((found[2] - 0.275, found[2] + 0.275))
    assert ex.DEFAULT_BOX_HALF_KEV == 0.275


def test_default_box_refuses_without_an_edge(tmp_path):
    assert ex.edge_line(4.5) is None                  # no K or L3 edge of the table within 0.06 keV of 4.5 keV
    exp = _one_scan(tmp_path, 'escan 4.5 4.4 4.6 4 1', 'a')
    with pytest.raises(ValueError, match='no edge of the table within .* of 4.5 keV: give window='):
        ex.default_box(exp, [1])
    exp = _one_scan(tmp_path, 'ascan ih 0 0 4 1', 'b')   # no start energy to read
    assert ex.scan_start_kev(exp, 1) is None and ex._scan_edge(exp, 1) is None
    with pytest.raises(ValueError, match='no start energy.*give window='):
        ex.default_box(exp, [1])


def test_experiment_exafs_equals_the_module_call(tmp_path):
    exp, scans = _escan_run(tmp_path)
    a = exp.exafs(scans, window=(4.8, 5.2), absorbers='point', errors='legacy')
    b = ex.exafs(exp, scans, (4.8, 5.2), absorbers='point', errors='legacy')
    np.testing.assert_array_equal(a.rows, b.rows)


def test_exafs_saved_and_remade(tmp_path):
    exp, scans = _escan_run(tmp_path)
    recipe = ex.script_line(scans, (4.8, 5.2), absorbers='point', errors='legacy')
    assert recipe.startswith('res = exp.exafs([')
    call, res, used, _pts = live.remake(recipe, scans, exp)
    np.testing.assert_array_equal(res.rows, exp.exafs(scans, window=(4.8, 5.2), absorbers='point',
                                                      errors='legacy').rows)
    kind, items = live.item_for(call, res, used)
    assert kind == 'exafs' and 'exafs' in workbook.KINDS
    assert items[0]['columns'] == list(ex.COLUMNS)
    wb = workbook.Workbook(str(tmp_path / 'wb.xlsx'))
    rid = wb.add_result(kind, recipe=recipe, origin='auto', **items[0])
    wb.save()
    assert rid
