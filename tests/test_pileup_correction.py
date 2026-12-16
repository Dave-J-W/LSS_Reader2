"""The pile-up correction, an option of Fit lines (#421; 'auto' by default since the owner's answer of 2026-12-14:
on for the seven-element Xspress3X's files): ``lss_core.pileup.correction`` and its wiring into Fit lines
(``lss_core.fitlines``: ``pileup_mode``, ``pileup_wanted``, ``pileup_for``, ``plan``, ``outcome``, ``recipe_line``,
``elements_rows``) and the scripting path (``FluorescenceResult.fit_lines`` / ``fit_elements`` with ``pileup=``,
off by default there).

Known truth: the synthetic seven-element scan of ``synthetic/elements_scan.py`` drawn with a pile-up loss per event
(``tau_s``): every element's spectrum times r / R, r = R e^(-tau r) its recorded rate. The correction e^(tau r),
r read from the drawn counts, gives the line back. The real-data test is ``test_private_pileup_correction.py``.
"""
import dataclasses
import math

import numpy as np
import pytest

from lss_core import fitlines, mcaelements, mcaelements_fit, pileup
from lss_core.experiment import Experiment
from lss_core.fitcore import peaks
from synthetic import elements_scan as me

TAU = 15e-6           # s: about 10 % lost at the synthetic scan's rates (about 7 kcps per element)
SETTING = dict(tau_us=15.0, sigma_tau_us=1.0)
OPTIONS = peaks.FitOptions(background='linear', n_peaks=1, x_range=me.WINDOW)


@pytest.fixture(scope='module')
def lossy(tmp_path_factory):
    return me.write(str(tmp_path_factory.mktemp('lossy')), n=10, seed=7, dt=[1.02] * 7, tau_s=TAU)


@pytest.fixture(scope='module')
def plain(tmp_path_factory):
    """No #@DCT lines: not the detector tau was measured on."""
    return me.write(str(tmp_path_factory.mktemp('plain')), n=4, seed=3)


def _mca(path):
    import os
    return os.path.join(os.path.dirname(path), 'vortex', '%s_1_mca' % me.NAME)


def _want(truth):
    return truth['area'].sum(axis=0) / truth['monitor']


def test_the_factors():
    r = np.array([[1e5, 2e5], [np.nan, np.nan], [2e6, 0.0]])
    c = pileup.correction(r)
    tau, sig = pileup.TAU_XSPRESS3X_S, pileup.SIGMA_TAU_XSPRESS3X_S
    assert c.tau_s == tau and c.sigma_tau_s == sig and 'Xspress3X' in c.tau_from
    np.testing.assert_allclose(c.factor[0], np.exp(tau * r[0]), rtol=1e-14)
    np.testing.assert_allclose(c.factor_err[0], r[0] * np.exp(tau * r[0]) * sig, rtol=1e-14)
    assert np.all(c.factor[1] == 1.0) and np.all(c.factor_err[1] == 0.0) and np.all(np.isnan(c.rates[1]))
    want = (1e5 * math.exp(tau * 1e5) + 2e5 * math.exp(tau * 2e5)) / 3e5     # weighted by the rates
    assert c.sum_factor[0] == pytest.approx(want, rel=1e-14) and c.sum_factor[1] == 1.0
    assert c.sum_factor[2] == pytest.approx(math.exp(tau * 2e6), rel=1e-14)   # a quiet element weighs nothing
    assert c.n_unknown == 1 and c.n_beyond == 1 and c.elements == [1, 2]
    assert c.settings() == dict(tau_us=0.85, sigma_tau_us=0.12)
    lo, hi = c.span()
    assert lo == 1.0 and hi == pytest.approx(math.exp(tau * 2e6))
    assert c.words().startswith(', pile-up corrected (tau 0.85 +- 0.12 us, factors 1.000 to ')
    note = c.notice()
    assert 'not in the error bars' in note and '1 of 3 spectra have none' in note and 'extrapolated' in note
    typed = pileup.correction(r[:1], 2e-6, elements=[4, 7])
    assert typed.sigma_tau_s == 0.0 and typed.tau_from == 'as set' and np.all(typed.factor_err == 0.0)
    cols = c.columns([2, 5])
    assert cols.elements == [2, 5] and cols.factor.shape == (3, 2)
    np.testing.assert_array_equal(cols.factor[:, 0], c.factor[:, 1])
    assert np.all(cols.factor[:, 1] == 1.0) and np.all(np.isnan(cols.rates[:, 1]))
    np.testing.assert_array_equal(cols.sum_factor, c.sum_factor)
    one = pileup.correction(np.array([1e5, 3e5]))                 # (P,): one element
    np.testing.assert_allclose(one.sum_factor, np.exp(tau * np.array([1e5, 3e5])), rtol=1e-14)


def test_correct_rows_scales_the_intensities_only():
    c = pileup.correction(np.array([[1e5], [4e5]]))
    rows = [[1, 0.01, 10.0, 5.0, 0.5, 6.0, 0.6], [2, 0.02, 10.0, 7.0, 0.7]]
    out = pileup.correct_rows(rows, c)
    f = c.sum_factor
    assert out[0][:3] == rows[0][:3] and out[1][:3] == rows[1][:3]
    assert out[0][3:] == pytest.approx([5.0 * f[0], 0.5 * f[0], 6.0 * f[0], 0.6 * f[0]])
    assert out[1][3:] == pytest.approx([7.0 * f[1], 0.7 * f[1]])
    assert rows[0][3] == 5.0                    # the rows given are not changed


def test_correct_elements_fit():
    P = 3
    each = {e: dict(I=np.full(P, 10.0 * e), dI=np.full(P, 1.0), area=np.full(P, 0.1 * e), area_err=np.full(P, 0.01),
                    height=np.ones(P), height_err=np.full(P, 0.1), background=np.ones(P), centre=np.full(P, 5.0),
                    fwhm=np.full(P, 0.16), chi2_dof=np.ones(P), dof=np.ones(P), results=[None] * P)
            for e in (1, 2)}
    each[2]['I'][1] = np.nan
    fit = mcaelements_fit.ElementsFit('m', {}, each, dict(I=np.array([30.0, 10.0, 30.0]), dI=np.full(P, 1.5),
                                                          method='m'),
                                      {e: dict(notes=['a note'], centre_offset=np.zeros(P), summing_cost=np.zeros(P),
                                               words=[[]] * P) for e in (1, 2)},
                                      total_I=np.full(P, 31.0), total_dI=np.full(P, 1.2))
    c = pileup.correction(np.array([[1e5, 3e5], [2e5, np.nan], [0.0, 1e6]]), elements=[1, 2])
    new = pileup.correct_elements_fit(fit, c)
    for j, e in enumerate((1, 2)):
        for k in ('I', 'dI', 'area', 'area_err', 'height', 'height_err', 'background'):
            np.testing.assert_allclose(new.each[e][k], np.asarray(each[e][k]) * c.factor[:, j], rtol=1e-14)
        np.testing.assert_array_equal(new.each[e]['centre'], each[e]['centre'])
        assert new.flags[e]['notes'][0] == 'a note' and new.flags[e]['notes'][1].startswith('pile-up corrected')
        assert fit.flags[e]['notes'] == ['a note']          # the fit given is not changed
    np.testing.assert_allclose(new.combined['I'], np.nansum([new.each[1]['I'], new.each[2]['I']], axis=0))
    rms = np.sqrt((c.factor[:, 0] ** 2 + np.where([True, False, True], c.factor[:, 1] ** 2, 0.0))
                  / np.array([2, 1, 2]))
    np.testing.assert_allclose(new.combined['dI'], 1.5 * rms, rtol=1e-12)
    np.testing.assert_allclose(new.total_I, 31.0 * c.sum_factor, rtol=1e-14)
    np.testing.assert_allclose(new.total_dI, 1.2 * c.sum_factor, rtol=1e-14)


def test_pileup_for(lossy, plain):
    es = mcaelements.read(_mca(lossy[0]))
    ents = [(es, p) for p in range(es.counts.shape[0])]
    # off when the switch is off. Before the owner's answer on #421 (2026-12-14) this was the default: {} gave
    # (None, ''); now {} is 'auto', which corrects this file (test_auto_is_the_window_default)
    assert fitlines.pileup_for(ents, dict(pileup=False)) == (None, '')
    none, said = fitlines.pileup_for([None, None], dict(pileup=True))
    assert none is None and '2 of 2 spectra have none' in said
    corr, said = fitlines.pileup_for(ents, dict(pileup=True))
    assert said == '' and corr.tau_s == pileup.TAU_XSPRESS3X_S and corr.elements == list(range(1, 8))
    np.testing.assert_allclose(corr.rates, pileup.element_rates(es), rtol=1e-14)
    sub, _ = fitlines.pileup_for(ents + [None], dict(pileup=True, pileup_tau_us=15.0), elements=[2, 4])
    assert sub.elements == [2, 4] and sub.tau_s == pytest.approx(TAU) and sub.n_unknown == 1
    pl = mcaelements.read(_mca(plain[0]))
    no, said = fitlines.pileup_for([(pl, 0)], dict(pileup=True))
    assert no is None and said == 'Fit lines: ' + pileup.NO_TAU
    typed, said = fitlines.pileup_for([(pl, 0)], dict(pileup=True, pileup_tau_us=1.0))
    assert said == '' and typed.tau_s == pytest.approx(1e-6) and typed.tau_from == 'as set'


@pytest.mark.parametrize('nchan, flag, measured', [(7, 'Enable', True), (4, 'Enable', False), (7, 'Disable', False)])
def test_the_measured_detector_is_told_by_its_file(tmp_path, nchan, flag, measured):
    """tau measured on the seven-element Xspress3X goes only to its files: seven elements, every #@DCT flag 'Enable'
    (#612: the borrowed four-element unit and the earlier one-channel set-up are other detectors)."""
    from synthetic.mca_elements import write_mca_elements
    path = str(tmp_path / 'syn_1_mca')
    write_mca_elements(path, npts=2, nchan=nchan, flag=flag)
    es = mcaelements.read(path)
    assert pileup.measured_detector([(es, 0), None]) is measured
    corr, said = fitlines.pileup_for([(es, 0), (es, 1)], dict(pileup=True))
    assert (corr is not None) is measured and (said == '') is measured
    # the default, 'auto': the same files corrected, the others left as they are without a word
    assert fitlines.pileup_wanted({}, [(es, 0), (es, 1)]) is measured
    auto, said = fitlines.pileup_for([(es, 0), (es, 1)], {})
    assert (auto is not None) is measured and said == ''


def test_auto_is_the_window_default(lossy, plain):
    """The owner's answer on #421 (2026-12-14): the Fit options' pile-up switch is 'auto' by default, on for the
    seven-element Xspress3X's files, off for any other detector's without a word unless a tau is typed."""
    assert pileup.PILEUP_DEFAULT == 'auto' and pileup.PILEUP_MODES == ('auto', True, False)
    for lo in ({}, None, dict(pileup=None), dict(pileup='auto'), fitlines.line_options({})):
        assert fitlines.pileup_mode(lo) == 'auto'
    assert fitlines.pileup_mode(dict(pileup=True)) is True and fitlines.pileup_mode(dict(pileup=False)) is False
    es = mcaelements.read(_mca(lossy[0]))
    ents = [(es, p) for p in range(es.counts.shape[0])]
    pl = mcaelements.read(_mca(plain[0]))
    pents = [(pl, p) for p in range(pl.counts.shape[0])]
    # what the check box shows
    assert fitlines.pileup_wanted({}, ents) is True and fitlines.pileup_wanted({}, ents + [None]) is True
    assert fitlines.pileup_wanted({}, pents) is False
    assert fitlines.pileup_wanted(dict(pileup_tau_us=1.0), pents) is True
    assert fitlines.pileup_wanted({}, [None, None]) is False and fitlines.pileup_wanted({}, []) is False
    assert fitlines.pileup_wanted(dict(pileup=False), ents) is False
    assert fitlines.pileup_wanted(dict(pileup=True), pents) is True
    # what Fit lines does with it: the measured detector's files corrected as with the box ticked
    auto, said = fitlines.pileup_for(ents, {})
    on, _ = fitlines.pileup_for(ents, dict(pileup=True))
    assert said == '' and auto.tau_s == pileup.TAU_XSPRESS3X_S
    np.testing.assert_array_equal(auto.sum_factor, on.sum_factor)
    assert np.all(auto.sum_factor > 1.0)
    # another detector's: nothing, and no NO_TAU notice (True says it); a typed tau corrects them
    assert fitlines.pileup_for(pents, {}) == (None, '')
    typed, said = fitlines.pileup_for(pents, dict(pileup_tau_us=1.0))
    assert said == '' and typed.tau_s == pytest.approx(1e-6) and typed.tau_from == 'as set'
    # no per-element data: nothing, silently (True says so)
    assert fitlines.pileup_for([None, None], {}) == (None, '')


def test_auto_on_the_scripting_path(lossy, plain):
    """pileup='auto' on the scripting path: the measured detector's files as with True, another's left as they are.
    The scripting default stays off, so a recipe saved without pileup= is remade as it was."""
    path, _truth = lossy
    raw = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    raw.fit_lines(OPTIONS)
    assert raw.pileup is None
    auto = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    auto.fit_lines(OPTIONS, pileup='auto')
    np.testing.assert_array_equal(auto.pileup.sum_factor, auto.pileup_correction(True).sum_factor)
    np.testing.assert_allclose(np.array([r[3] for r in auto.rows]),
                               np.array([r[3] for r in raw.rows]) * auto.pileup.sum_factor, rtol=1e-12)
    pl = Experiment(plain[0]).fluorescence([1], window=me.WINDOW, elements=True)
    assert pl.pileup_correction('auto') is None
    ref = Experiment(plain[0]).fluorescence([1], window=me.WINDOW, elements=True)
    ref.fit_lines(OPTIONS)
    pl.fit_lines(OPTIONS, pileup='auto')                 # no error: left uncorrected
    assert pl.pileup is None and 'pile-up' not in pl.header()
    np.testing.assert_array_equal(np.asarray(pl.rows, float), np.asarray(ref.rows, float))
    assert pl.apply_pileup('auto') is None and pl.pileup is None
    el = Experiment(plain[0]).fluorescence([1], window=me.WINDOW, elements=True)
    el.fit_elements(pileup='auto')
    el0 = Experiment(plain[0]).fluorescence([1], window=me.WINDOW, elements=True)
    el0.fit_elements()
    assert el.pileup is None
    np.testing.assert_array_equal(np.asarray(el.rows, float), np.asarray(el0.rows, float))
    ea = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    ea.fit_elements(pileup='auto')
    assert ea.pileup is not None and ea.pileup.tau_s == pileup.TAU_XSPRESS3X_S


def test_the_scripting_path_gives_the_line_back(lossy, tmp_path):
    """fit_lines with pileup= : the rows read the truth (pulls about 0 and 1); without it they read low by the loss.
    fit_elements with pileup= too. The header names the correction and save writes the factors apart."""
    path, truth = lossy
    want = _want(truth)
    raw = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    raw.fit_lines(OPTIONS)
    low = np.array([r[3] for r in raw.rows]) / want
    assert 0.85 < low.mean() < 0.95                      # about 10 % lost

    flu = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    flu.fit_lines(OPTIONS, pileup=SETTING)
    I, dI = (np.array([r[k] for r in flu.rows]) for k in (3, 4))
    pull = (I - want) / dI
    assert abs(pull.mean()) < 3 / math.sqrt(len(pull)) + 0.25 and 0.4 < pull.std() < 1.8
    assert flu.pileup is not None and flu.pileup.tau_s == pytest.approx(TAU)
    np.testing.assert_allclose(I, np.array([r[3] for r in raw.rows]) * flu.pileup.sum_factor, rtol=1e-12)
    assert ', pile-up corrected (tau 15 +- 1 us' in flu.header()
    flu.save(str(tmp_path / 'out'))
    lines = (tmp_path / 'out_flu_pileup.txt').read_text(encoding='utf-8').splitlines()
    assert lines[2] == '#qz\tF\tsigma_F\tI_err_from_tau' and len(lines) == 3 + len(flu.rows)
    F, sF, err = (float(v) for v in lines[3].split('\t')[1:])
    assert F == pytest.approx(flu.pileup.sum_factor[0], rel=1e-5) and err == pytest.approx(I[0] * sF / F, rel=1e-4)

    el = Experiment(path).fluorescence([1], window=me.WINDOW, elements=True)
    el.fit_elements(pileup=SETTING)
    Ie, dIe = (np.array([r[k] for r in el.rows]) for k in (3, 4))
    pull = (Ie - want) / dIe
    assert abs(pull.mean()) < 3 / math.sqrt(len(pull)) + 0.25 and 0.4 < pull.std() < 1.8
    assert el.pileup.elements == list(range(1, 8)) and el.header().endswith(el.pileup.words())


def test_pileup_true_needs_the_measured_detector(lossy, plain):
    flu = Experiment(plain[0]).fluorescence([1], window=me.WINDOW, elements=True)
    with pytest.raises(ValueError, match='measured only on'):
        flu.fit_lines(OPTIONS, pileup=True)
    ok = Experiment(lossy[0]).fluorescence([1], window=me.WINDOW, elements=True)
    corr = ok.pileup_correction(True)
    assert corr.tau_s == pileup.TAU_XSPRESS3X_S and np.all(corr.sum_factor > 1.0)
    ok.select([0, 2])
    np.testing.assert_array_equal(ok.pileup_correction(True).rates, corr.rates[[0, 2]])


def test_the_window_path_equals_the_scripting_path(lossy):
    """plan + run + outcome with the correction from pileup_for give the rows FluorescenceResult.fit_lines gives
    with the recipe's settings; the recipe line carries pileup= only when it is on; the per-element store takes
    each element's own factor."""
    path, truth = lossy
    exp = Experiment(path)
    flu = exp.fluorescence([1], window=me.WINDOW, elements=True)
    pars = [p for _s, _n, _d, p in exp.spectra([1])]
    es = mcaelements.read(_mca(path))
    ents = [(es, p) for p in range(es.counts.shape[0])]
    corr, _ = fitlines.pileup_for(ents, dict(pileup=True, pileup_tau_us=15.0, pileup_sigma_tau_us=1.0))
    p = fitlines.plan(flu.spectra, pars, OPTIONS, line_opts=fitlines.line_options({}), pileup=corr)
    both = fitlines.run(p)
    out = fitlines.outcome(p, both, list(range(len(pars))), pars, [1])
    assert out.lines_fit['pileup'] == SETTING and out.pileup is corr
    assert corr.words() in out.command and any(t.startswith('Fit lines, pile-up:') for t, _l in out.notices)
    ref = exp.fluorescence([1], window=me.WINDOW, elements=True)
    ref.fit_lines(**{k: v for k, v in out.lines_fit.items() if k in fitlines.FIT_LINES_KEYS + ('pileup',)})
    np.testing.assert_allclose(np.asarray(out.rows, float), np.asarray(ref.rows, float), rtol=1e-10)
    line = fitlines.recipe_line(out.lines_fit)
    assert ", pileup={'tau_us': 15.0, 'sigma_tau_us': 1.0})" in line
    off = fitlines.plan(flu.spectra, pars, OPTIONS, line_opts=fitlines.line_options({}))
    plain_out = fitlines.outcome(off, both, list(range(len(pars))), pars, [1])
    assert 'pileup' not in plain_out.lines_fit and 'pileup' not in fitlines.recipe_line(plain_out.lines_fit)
    assert 'pile-up' not in plain_out.command and plain_out.pileup is None
    np.testing.assert_allclose(np.asarray(out.rows, float)[:, 3], np.asarray(plain_out.rows, float)[:, 3]
                               * corr.sum_factor, rtol=1e-12)
    with pytest.raises(ValueError, match='points for'):
        fitlines.plan(flu.spectra[:-1], pars[:-1], OPTIONS, pileup=corr)

    series = mcaelements_fit.series_of(es)
    fit = mcaelements_fit.fit_elements(series['each'], series['total'], dict(options=OPTIONS), sum_result=both)
    _t, raw, _n = fitlines.elements_rows(fit, list(range(len(pars))), pars)
    _t, data, _n = fitlines.elements_rows(fit, list(range(len(pars))), pars, pileup=corr)
    for j, e in enumerate(data.elements):
        np.testing.assert_allclose(data.each[e]['I'], raw.each[e]['I'] * corr.factor[:, j], rtol=1e-12)
    pull = (data.combined_I - _want(truth)) / data.combined_dI
    assert abs(pull.mean()) < 3 / math.sqrt(len(pull)) + 0.25 and 0.4 < pull.std() < 1.8
