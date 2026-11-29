"""PyMca beside the reader's line fit (the owner, 2026-11-29, #144: "as an
option only"; lss_core.xrf_pymca). The port reproduces the tuned shootout's
PyMca SNIP 15 setting (C78) on its own synthetic spectra; the option adds
PyMca's area beside the reader's fit and changes nothing else."""
import os
import sys

import numpy as np
import pytest

pytest.importorskip('PyMca5')

from lss_core import xrf_pymca as P  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))


def test_the_port_is_the_shootouts_setting():
    """On the shootout's 'hard' condition (Zn 1e3 on 1e6 elastic, 10 keV),
    four spectra of its committed seed: PyMca SNIP 15 as the shootout calls
    it on raw counts, and the port on the reader's normalised spectra with
    the same noise and Fano, agree to 0.5 % (3 of 4 exactly; measured
    2026-11-29)."""
    import xrf_shootout as X
    cond = X.conditions()['hard']
    spec = cond.spectrum()
    rng = np.random.default_rng([20261125, 0, 0])
    counts = [spec.draw(rng) for _ in range(4)]
    ref = X.pymca(cond, [spec] * 4, counts, background=(1, 15, 0))
    data = [X._normalise(c, spec.calib) for c in counts]
    mine, notes = P.fit_series(data, cond.fit_range(), cond.beam.energy, cond.target,
                               noise_kev=cond.detector.noise, fano=cond.detector.fano)
    for r, m in zip(ref, mine):
        assert m[0] * X.SCALE == pytest.approx(r[0], rel=5e-3) and m[1] * X.SCALE == pytest.approx(r[1], rel=5e-3)
    assert 'SNIP 15' in notes[0] and P.SNIP == 15


def test_the_element_is_named_from_the_line():
    assert P.line_group(8.64)[0] == 'Zn K' and P.line_group(6.40)[0] == 'Fe K'
    assert P.line_group(10.551)[0] == 'Pb L' and P.line_group(10.544)[0] == 'As K'   # the near pair: nearest wins
    assert P.line_group(8.3, tolerance=1e-4)[0] is None
    assert P.fit_range('Zn K', 10.0, np.linspace(1, 12, 100)) == pytest.approx((8.639 - 1.5, 10.6), abs=1e-3)


def test_fit_lines_reports_it_beside_and_saves_it(tmp_path):
    import synth
    from lss_core import peaks
    from lss_core.experiment import Experiment
    exp = Experiment(synth.make_xfntr_dataset(str(tmp_path / 'xf'))[0])
    scans = sorted(n for n in exp.scans if exp.scans[n].detector == 'Vortex')
    opts = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(5.6, 7.2))
    plain = exp.fluorescence(scans, window=(5.6, 7.2))
    plain.fit_lines(opts)
    flu = exp.fluorescence(scans, window=(5.6, 7.2))
    flu.fit_lines(opts, pymca=True)
    assert np.allclose(np.asarray(flu.rows, float), np.asarray(plain.rows, float), equal_nan=True)   # nothing else moves
    assert plain.pymca is None and flu.pymca['group'] is not None
    assert len(flu.pymca['fits']) == len(flu.rows) and any(f is not None for f in flu.pymca['fits'])
    flu.save(str(tmp_path / 'run'))
    plain.save(str(tmp_path / 'plain'))
    assert os.path.exists(str(tmp_path / 'run_flu_pymca.txt')) and not os.path.exists(str(tmp_path / 'plain_flu_pymca.txt'))
    head = open(str(tmp_path / 'run_flu_pymca.txt')).readline()
    assert 'PyMca' in head and 'SNIP 15' in head


@pytest.mark.gui
def test_the_window_option_is_off_by_default_and_shows_pymca_when_on(loaded, qapp, dataset, recorder, tmp_path):
    import sweep
    w = loaded
    w.prefs['auto_save'] = False
    assert w.prefs.get('mca_pymca_beside') is False
    sweep.state_mca_frames(w, qapp, dataset)
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.mcaPymcaAligned() is None and not any('PyMca' in w.ui.mcaDataListWidget.item(i).text()
                                                   for i in range(w.ui.mcaDataListWidget.count()))
    w.prefs['mca_pymca_beside'] = True
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    fits = w.mcaPymcaAligned()
    assert fits is not None and len(fits) == len(w.mcaIntData)
    if any(f is not None for f in fits):
        assert any('PyMca' in w.ui.mcaDataListWidget.item(i).text() for i in range(w.ui.mcaDataListWidget.count()))
        assert 'pymca=True' in w.recipe(w.fluorescenceScript)
    assert any('PyMca beside' in m for m in recorder.messages)
    recorder.save_name = str(tmp_path / 'flu')
    w.mcaSaveIntData()
    qapp.processEvents()
    assert os.path.exists(str(tmp_path / 'flu_flu.txt'))
    w.prefs['mca_pymca_beside'] = False
    assert recorder.exceptions == []
