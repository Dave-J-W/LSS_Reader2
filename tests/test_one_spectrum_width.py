"""#484 (a defect fixed at once, #486): the recommended fit of one spectrum keeps the detector's width
(#334). The reader's table chose readereach:m=p1p3+fallback, the spectrum's own width, for every single spectrum;
with the calibration off (gain +0.003, offset +0.02 keV) that width ran to 0.25-0.41 keV and read 2.8 x the line
with errors 3 x too small (docs/studies/finish_line)."""
import numpy as np
import pytest

from fitstudies import xrf_shootout as xs
from lss_core.fitcore import fluorescence as fluo, peaks


def _one(name, seed):
    cond = xs.conditions()[name]
    spec = cond.spectrum()
    counts = spec.draw(np.random.default_rng([seed, 1]))
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                         x_range=cond.box_range(), window=50.0)
    return cond, [xs._normalise(counts, spec.calib)], o


def test_the_twin_is_the_same_fit_at_the_detectors_width():
    assert fluo.one_spectrum_twin('readereach:m=p1p3+fallback') == 'readereach:m=p1p2p3+credible'
    assert fluo.one_spectrum_twin('readereach:m=p1+credible') == 'readereach:m=p1p2+credible'
    assert fluo.one_spectrum_twin('p1p3') == 'p1p2p3' and fluo.one_spectrum_twin('p1') == 'p1p2'
    assert fluo.one_spectrum_twin('fit_data') is None                  # data weights: no detector's-width form
    assert fluo.one_spectrum_twin('template:win=2/series=1') is None   # not one of the reader's fits
    for m in ('readereach:m=p1p3+fallback', 'p1p3+credible', 'p1'):
        free, _ = fluo.reader_method(m, 1)
        twin, _ = fluo.reader_method(fluo.one_spectrum_twin(m), 1)
        assert twin == dict(free, detector_width=True, credible=free['credible']), m


def test_one_spectrum_runs_at_the_detectors_width_with_its_own_errors():
    """The committed reader table picks readereach:m=p1p3+fallback for a single spectrum; it now runs as
    readereach:m=p1p2p3+credible, number for number the fit at the detector's width, errors unscaled, and the
    free width is named in what was tried."""
    seen = 0
    for name, seed in [('counts_1000', s) for s in range(3)] + [('offset_+0.02', s) for s in range(3)]:
        cond, data, o = _one(name, seed)
        kw = dict(noise_kev=float(cond.detector.noise), beam_kev=float(cond.beam.energy), noise_set=True)
        got = fluo.fit_line_series_recommended(data, o, experiment_type='single_spectrum', detector_width=None, **kw)
        assert got['chosen'] == 'readereach:m=p1p3+fallback'
        assert got['tried'][0][0] == 'readereach:m=p1p3+fallback'
        assert got['tried'][0][1].startswith("run at the detector's width instead")
        assert got['error_scale'] == 1.0
        if got['method'] == 'default':                 # the line check refused: the fit as set, the window's auto
            assert got['fit']['detector_width'] is None    # the detector's width for one spectrum (#334)
            app = fluo.fit_line_series(data, o, detector_width=None, **kw)
            assert [r.peaks[got['j']].area for r in got['each']] == [r.peaks[app['j']].area for r in app['each']]
            continue
        assert got['fit']['detector_width'] is True
        seen += 1
        assert got['method'] == 'readereach:m=p1p2p3+credible'
        app = fluo.fit_line_series(data, o, poisson=True, detector_width=True, strip_escapes=True, credible=True,
                                   **kw)
        assert [r.peaks[got['j']].area for r in got['each']] == [r.peaks[app['j']].area for r in app['each']]
        assert [r.peaks[got['j']].area_err for r in got['each']] == [r.peaks[app['j']].area_err for r in app['each']]
        assert "the width from the detector" in got['reason']
    assert seen >= 1


def test_the_twin_is_named_in_plain_words():
    """The shipped table labels no detector's-width twin, so its words come from its options: the window's messages
    and recipe never show a bare id."""
    table = fluo.read_rules()
    want = {'readereach:m=p1p3+fallback': "The reader's Poisson fit, width fixed at the detector's resolution, Si "
                                          "escape peaks stripped, with Fit lines' check of the sum's line and its "
                                          "line test, each spectrum alone",
            'readereach:m=p1+credible': "The reader's Poisson fit, width fixed at the detector's resolution, with "
                                        "Fit lines' check of the sum's line and its line test, each spectrum alone"}
    for m, words in want.items():
        twin = fluo.one_spectrum_twin(m)
        assert twin not in table['labels'] and fluo._reader_fit_words(twin) == words
    assert fluo._reader_fit_words('nonesuch+credible') is None                 # not one of the reader's fits
    assert fluo._method_words(table, 'p1p3') == '%s (p1p3)' % table['labels']['p1p3']    # other ids: as before
    ran = 0
    for seed in range(3):
        cond, data, o = _one('counts_1000', seed)
        got = fluo.fit_line_series_recommended(data, o, experiment_type='single_spectrum', detector_width=None,
                                               noise_kev=float(cond.detector.noise),
                                               beam_kev=float(cond.beam.energy), noise_set=True)
        if got['method'] != 'readereach:m=p1p2p3+credible':
            continue
        ran += 1
        label = '%s (%s)' % (want['readereach:m=p1p3+fallback'], got['method'])
        assert got['label'] == label
        assert fluo.recommended_words(got).startswith('Fit method chosen from the conditions: %s.' % label)
        assert 'Ran %s (the area method, at the detector\'s width)' % label in got['reason']
    assert ran
    assert 'readereach:m=p1p2p3+credible' not in table['labels']               # the caller's table is not changed


def test_without_the_noise_set_one_spectrum_gets_the_fit_as_set():
    """The detector's-width form needs the noise set (DETECTOR_WIDTH_NEEDS), so with the window's default noise the
    fit as set runs: with the window's width 'auto', the detector's width for one spectrum (#334, #459)."""
    cond, data, o = _one('offset_+0.02', 0)
    got = fluo.fit_line_series_recommended(data, o, experiment_type='single_spectrum', detector_width=None,
                                           beam_kev=float(cond.beam.energy))
    assert got['method'] == 'default' and got['fit']['detector_width'] is None
    assert any(m == 'readereach:m=p1p2p3+credible' and fluo.DETECTOR_WIDTH_NEEDS in why for m, why in got['tried'])
    app = fluo.fit_line_series(data, o, beam_kev=float(cond.beam.energy), detector_width=None)
    assert [r.peaks[got['j']].area for r in got['each']] == [r.peaks[app['j']].area for r in app['each']]


def test_a_series_keeps_the_tables_free_width():
    """Only one spectrum changes: a series' sum shows its own width, so the table's choice runs as it was."""
    cond = xs.conditions()['counts_1000']
    spec = cond.spectrum()
    rng = np.random.default_rng([3, 1])
    data = [xs._normalise(spec.draw(rng), spec.calib) for _ in range(cond.series)]
    o = peaks.FitOptions(shape='gaussian', background='quadratic', n_peaks=1, centres=(cond.line,),
                         x_range=cond.box_range(), window=50.0)
    got = fluo.fit_line_series_recommended(data, o, experiment_type='xfntr', noise_kev=float(cond.detector.noise),
                                           beam_kev=float(cond.beam.energy), noise_set=True)
    assert not any("run at the detector's width instead" in why for _, why in got['tried'])
    # the table's template fit is not in the reader; its fallback, the sum's free width, runs as before
    assert got['method'] == 'p1p3+fallback' and got['fit']['detector_width'] is False


@pytest.mark.parametrize('name', ['offset_+0.02', 'gain_+0.003'])
def test_off_calibration_one_spectrum_no_longer_runs_away(name):
    """Six spectra of each off-calibration condition: the free width read 1.5-7 x the line; at the detector's width
    every one reads below 1.3 x."""
    for seed in range(6):
        cond, data, o = _one(name, seed)
        truth = xs.mm.family_photons(cond.spectrum(), cond.target)
        got = fluo.fit_line_series_recommended(data, o, experiment_type='single_spectrum', detector_width=None,
                                               noise_kev=float(cond.detector.noise),
                                               beam_kev=float(cond.beam.energy), noise_set=True)
        area = got['each'][0].peaks[got['j']].area / got['step'] * xs.SCALE
        assert area / truth < 1.3, (name, seed, area / truth)
