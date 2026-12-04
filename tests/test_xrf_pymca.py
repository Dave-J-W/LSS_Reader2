"""PyMca beside the reader's line fit (the owner, 2026-11-29, #144: "as an
option only"; lss_core.fitcore.xrf_pymca). The port reproduces the tuned shootout's
PyMca SNIP 15 setting (C78) on its own synthetic spectra; the option adds
PyMca's area beside the reader's fit and changes nothing else. The shootout
scores the whole line family's area, so the comparisons with it ask for
``lines='family'``; the option itself reports the main line's (#352)."""
import os
import sys

import numpy as np
import pytest

pytest.importorskip('PyMca5')

from lss_core.fitcore import xrf_pymca as P  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests', 'tools'))


def test_the_port_is_the_shootouts_setting():
    """Mode 'each'. On the shootout's 'hard' condition (Zn 1e3 on 1e6 elastic, 10 keV),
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
                               noise_kev=cond.detector.noise, fano=cond.detector.fano, mode='each', lines='family')
    for r, m in zip(ref, mine):
        assert m[0] * X.SCALE == pytest.approx(r[0], rel=5e-3) and m[1] * X.SCALE == pytest.approx(r[1], rel=5e-3)
    assert 'SNIP 15' in notes[0] and 'each spectrum alone' in notes[0] and P.SNIP == 15


def test_the_series_step_is_the_studys():
    """The default mode (the owner, 2026-11-29, after #251): PyMca's fit of the
    series' sum fixes the shapes and the continuum, each spectrum its
    amplitudes. On the 'hard' and 'smooth' conditions, six spectra of the
    committed seed, the port gives xrf_tune.pymca_series's areas and errors
    (measured: identical to 0.1)."""
    import xrf_shootout as X
    import xrf_tune as T
    for name in ('hard', 'smooth'):
        cond = X.conditions()[name]
        spec = cond.spectrum()
        rng = np.random.default_rng([20261125, 0, 0])
        counts = [spec.draw(rng) for _ in range(6)]
        ref = T.pymca_series(cond, [spec] * 6, counts, False, (1, 15, 0), 'fixed', 'full', 'fixed')
        data = [X._normalise(c, spec.calib) for c in counts]
        mine, notes = P.fit_series(data, cond.fit_range(), cond.beam.energy, cond.target,
                                   noise_kev=cond.detector.noise, fano=cond.detector.fano, lines='family')
        assert 'series' in notes[0]
        for r, m in zip(ref, mine):
            assert m[0] * X.SCALE == pytest.approx(r[0], rel=1e-6) and m[1] * X.SCALE == pytest.approx(r[1], rel=1e-6)
    with pytest.raises(ValueError):
        P.fit_series(data, cond.fit_range(), cond.beam.energy, cond.target, mode='sum')


def test_the_series_step_warns_through_the_critical_angle():
    """#352: across an XFNTR series the scatter grows many-fold through Qc, and the series step's shapes from the
    sum read the line low above the edge (measured 2026-12-02 on the shootout's 'xfntr_hard', 23 points, 4
    replicates: 0.93-1.0 of the truth below, 0.63-0.80 at Qz 0.05). Six of its points: the series step says so
    and points at 'each'; a steady series (the 'hard' condition repeated) gets no such note."""
    from dataclasses import replace
    import xrf_shootout as X
    sc = replace(X.series_conditions()['xfntr_hard'], qz=(0.006, 0.014, 0.02, 0.03, 0.04, 0.05))
    c = sc.cond
    specs, truth = sc.spectra()
    rng = np.random.default_rng([20261125, 7, 0])
    data = [X._normalise(s.draw(rng), specs[0].calib) for s in specs]
    fits, notes = P.fit_series(data, c.fit_range(), c.beam.energy, c.target, lines='family')
    r = np.array([f[0] * X.SCALE for f in fits]) / truth
    assert r[:3].min() > 0.9 and r[-1] < 0.8                  # right below the edge, low far above it
    assert any('change x' in n and "mode='each'" in n for n in notes), notes
    assert 'series' in notes[0]                               # the summary note stays first
    each, notes_each = P.fit_series(data, c.fit_range(), c.beam.energy, c.target, mode='each', lines='family')
    assert not any('change x' in n for n in notes_each)
    steady = X.conditions()['hard']
    spec = steady.spectrum()
    rng = np.random.default_rng([20261125, 0, 0])
    _, notes = P.fit_series([X._normalise(spec.draw(rng), spec.calib) for _ in range(4)], steady.fit_range(),
                            steady.beam.energy, steady.target)
    assert not any('change x' in n for n in notes)


def test_the_element_is_named_from_the_line():
    assert P.line_group(8.64)[0] == 'Zn K' and P.line_group(6.40)[0] == 'Fe K'
    assert P.line_group(10.551)[0] == 'Pb L' and P.line_group(10.544)[0] == 'As K'   # the near pair: nearest wins
    assert P.line_group(8.3, tolerance=1e-4)[0] is None
    assert P.fit_range('Zn K', 10.0, np.linspace(1, 12, 100)) == pytest.approx((8.639 - 1.5, 10.6), abs=1e-3)


def test_fit_lines_reports_it_beside_and_saves_it(tmp_path):
    import synth
    from lss_core.fitcore import peaks
    from lss_core.experiment import Experiment
    exp = Experiment(synth.make_xfntr_dataset(str(tmp_path / 'xf'))[0])
    scans = sorted(n for n in exp.scans if exp.scans[n].detector == 'Vortex')
    opts = peaks.FitOptions(background='quadratic', n_peaks=1, x_range=(5.6, 7.2))
    plain = exp.fluorescence(scans, window=(5.6, 7.2))
    plain.fit_lines(opts)
    flu = exp.fluorescence(scans, window=(5.6, 7.2))
    flu.fit_lines(opts, pymca=True)
    assert np.allclose(np.asarray(flu.rows, float), np.asarray(plain.rows, float), equal_nan=True)   # nothing else moves
    assert plain.pymca is None and flu.pymca['group'] is not None and flu.pymca['mode'] == 'series'
    each = exp.fluorescence(scans, window=(5.6, 7.2))
    each.fit_lines(opts, pymca=True, pymca_mode='each')
    assert each.pymca['mode'] == 'each' and len(each.pymca['fits']) == len(flu.pymca['fits'])
    assert len(flu.pymca['fits']) == len(flu.rows) and any(f is not None for f in flu.pymca['fits'])
    flu.save(str(tmp_path / 'run'))
    plain.save(str(tmp_path / 'plain'))
    assert os.path.exists(str(tmp_path / 'run_flu_pymca.txt')) and not os.path.exists(str(tmp_path / 'plain_flu_pymca.txt'))
    head = open(str(tmp_path / 'run_flu_pymca.txt')).readline()
    # #352: the strip is as near 0.15 keV as whole channels allow, so 8 of the synthetic run's 20 eV, 0.160 keV
    # (15 of 10 eV); the header said SNIP 15 whatever the strip
    assert "PyMca's fit, Fe K, SNIP 8 channels (0.160 keV), the main line's area" in head, head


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
    assert fits is not None and len(fits) == len(w.mcaIntData) and w.mcaPymca['mode'] == 'series'
    w.prefs['mca_pymca_each'] = True
    w.mcaFitLinesPushButton.click()
    qapp.processEvents()
    assert w.mcaPymca['mode'] == 'each' and "pymca_mode='each'" in w.recipe(w.fluorescenceScript)
    w.prefs['mca_pymca_each'] = False
    fits = w.mcaPymcaAligned()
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
