"""The between-scan step error as the sidecar's optional term (#375): never folded into 'stitch', so a fitter can
switch it on or off. Between_scans on: the patch used it, Σ and the error column carry it, and the sidecar takes it
out of 'stitch' and gives it under ``optional_terms`` (applied True). Off: Σ is today's, 'stitch' is Σ, and the
term is only offered from BETWEEN_SCANS_17C (applied False). Either way stitch + the applied term = Σ, the text
files never change, and XModFit's loader still takes the file (it ignores keys it does not know)."""
import json

import numpy as np
import pytest

import synth  # noqa: F401  (puts the synthetic package on the path)
from lss_core import covariance_export as ce, export, gls, patching, workbook
from lss_core.experiment import Experiment
from synthetic import xrr, xrr_images as xi, xrr_scans as xs


@pytest.fixture(scope='module')
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp('bsside')
    d = xs.measure(xrr.bare_water(), xs.chain_plan([(0.015, 0.06, 0.0025), (0.05, 0.28, 0.005), (0.26, 0.4, 0.01)],
                                                   overlap=3), seed=5)
    spec = xi.render(d, tmp, 'xrr')
    return Experiment(spec), sorted(d.scans)


def _side(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _stitch(d):
    return np.asarray([t for t in d['terms'] if t['name'] == 'stitch'][0]['cov'], float)


def _optional(d):
    return np.asarray(d['optional_terms'][0]['cov'], float)


def test_the_term_is_the_chain_with_only_the_steps():
    # one-hot rows (each scan on the one before): Σ_mm = Σ_(k <= m) X_k²
    S = ce.between_scan_cov(None, [0.01, 0.05])
    assert np.allclose(S, [[0, 0, 0], [0, 1e-4, 1e-4], [0, 1e-4, 1e-4 + 2.5e-3]], rtol=1e-12, atol=0)
    assert ce.between_scan_steps({1: np.array([[0.02, 1.0]]), 2: np.array([[0.1, 1.0]]), 3: np.array([[0.3, 1]])},
                                 [1, 2, 3], {0: 0.5, 1: None}) == {0: 0.0, 1: 0.056}      # not known: moved
    assert ce.between_scan_steps({1: np.array([[0.02, 1.0]]), 2: np.array([[0.1, 1.0]]), 3: np.array([[0.3, 1]])},
                                 [1, 2, 3], {0: 2.0, 1: 3.0}, moved={0: False, 1: False}) == {0: 0.0, 1: 0.056}


def test_on_it_is_taken_out_of_stitch_and_given_as_optional(run, tmp_path):
    exp, scans = run
    off = exp.reflectivity(scans, errors='budget', between_scans=False)
    on = exp.reflectivity(scans, errors='budget', between_scans=True)
    ref_on, _ = on.covariance()
    ref_off, _ = off.covariance()
    term = ref_on.optional_terms[0]
    assert term['name'] == ce.BETWEEN_SCAN and term['applied'] is True
    # a step at the last join only leaves every factor as it was: Σ_on = Σ_off + the term, exactly (Σ is linear
    # in C). With earlier steps too, the later factors move a little (test_between_scans), and Σ_off with them.
    last = exp.reflectivity(scans, errors='budget', between_scans=((0.0, 0.25, 0.0, None), (0.25, 9.0, 0.056, None)))
    ref_last, _ = last.covariance()
    assert np.allclose(ref_last.Sigma, ref_off.Sigma + ref_last.optional_terms[0]['cov'], rtol=1e-10, atol=1e-15)
    assert np.allclose(ref_on.Sigma, ref_off.Sigma + term['cov'], rtol=1e-2, atol=1e-12)   # a-rows move < 1 %
    for res, applied in ((on, True), (off, False)):
        name = str(tmp_path / ('on' if applied else 'off'))
        res.save(name, covariance='sidecar')
        plain = str(tmp_path / ('p_on' if applied else 'p_off'))
        res.save(plain)
        for tag in ('ref', 'rrf'):
            d = _side('%s_%s.cov.json' % (name, tag))
            opt = d['optional_terms'][0]
            assert opt['applied'] is applied
            assert opt['provenance']['applied'] is applied and opt['kind'] == 'multiplicative'
            assert opt['labels'] == [t for t in d['terms'] if t['name'] == 'stitch'][0]['labels']
            cd = ref_on if applied else ref_off
            S = 0.5 * (cd.Sigma + cd.Sigma.T)
            want = S - _optional(d) if applied else S
            assert np.allclose(_stitch(d), want, rtol=1e-9, atol=1e-15)
            assert np.all(np.linalg.eigvalsh(_stitch(d)) > -1e-12)      # still a covariance
            sc = gls.load('%s_%s.cov.json' % (name, tag))                # XModFit's loader takes it
            t = np.atleast_2d(np.loadtxt('%s_%s.txt' % (name, tag)))
            assert not sc.match_problems(t[:, 0], t[:, 1])
            with open('%s_%s.txt' % (name, tag), 'rb') as f, open('%s_%s.txt' % (plain, tag), 'rb') as g:
                assert f.read() == g.read()                              # no text file changes
    # on and off offer the same term (same table, same minutes), and with it off 'stitch' is Σ_off
    d_on, d_off = _side(str(tmp_path / 'on_ref.cov.json')), _side(str(tmp_path / 'off_ref.cov.json'))
    assert np.allclose(_optional(d_on), _optional(d_off), rtol=1e-2, atol=1e-12)   # same steps; a-rows within 1 %
    assert np.allclose(_stitch(d_on), _stitch(d_off), rtol=2e-2, atol=1e-12)   # its S2-S3 cell moves 1.4 % here
    prov = d_off['optional_terms'][0]['provenance']
    assert prov['steps'] == [on.settings['step_terms'].get(j, 0.0) for j in range(len(on.order) - 1)]
    assert len(prov['minutes']) == len(on.order) - 1 and 'DATA_NEEDS 17c' in prov['source']


def test_low_q_only_has_no_term(run):
    exp, scans = run
    low = exp.reflectivity(scans[:2], errors='budget')       # both joins below Qz 0.05 or under a minute
    ref, _ = low.covariance()
    steps = ce.between_scan_steps(low.per_scan, low.order, low.join_minutes)
    assert (ref.optional_terms is None) == (not any(steps.values()))
    if ref.optional_terms is None:
        assert 'optional_terms' not in ce.sidecar_dict(ref)


def test_the_workbook_keeps_it_and_the_export_writes_it(run, tmp_path):
    exp, scans = run
    res = exp.reflectivity(scans, errors='budget', between_scans=True)
    ref, _ = res.covariance()
    path = str(tmp_path / 'b_reader.xlsx')
    wb = workbook.Workbook(path)
    cv = dict(sigma_meas=ref.sigma_meas, W=ref.W, Sigma=ref.Sigma, labels=ref.labels,
              provenance={k: v for k, v in ref.provenance.items() if k != 'kind'}, parameters=ref.parameters,
              optional_terms=ref.optional_terms)
    rid = wb.add_result('reflectivity', scans, data=res.ref, columns=['Qz', 'R', 'dR'], label='R',
                        settings={'qc': res.settings['qc'], 'qoff': 0.0}, covariance=cv)
    wb.save()
    back = workbook.Workbook(path).covariance(rid)
    assert back['optional_terms'][0]['applied'] is True
    assert np.allclose(back['optional_terms'][0]['cov'], ref.optional_terms[0]['cov'], rtol=1e-12, atol=0)
    base = str(tmp_path / 'x')
    done = export.export_result(workbook.Workbook(path), rid, base, ('ref', 'rrf', 'cov'), save=False)
    assert not done.missing, done.missing
    d = _side(base + '_ref.cov.json')
    S = 0.5 * (ref.Sigma + ref.Sigma.T)
    assert np.allclose(_stitch(d) + _optional(d), S, rtol=1e-9, atol=1e-15)
    gls.load(base + '_ref.cov.json')


def test_the_95_percent_steps_are_given(run):
    exp, scans = run
    ref, _ = exp.reflectivity(scans, errors='budget').covariance()
    prov = ref.optional_terms[0]['provenance']
    for x, x95 in zip(prov['steps'], prov['steps_95']):
        assert (x95 is None) == (not x)
        if x:
            assert x95 > x
    assert patching.BETWEEN_SCANS_17C_95[2][2] == 0.12


def test_a_fitter_switches_it_on(run, tmp_path):
    """gls.load(optional=): off, the file's covariance is 'stitch' alone; on, stitch + the term, which for a
    patch made with between_scans is the reduction's own Σ again."""
    exp, scans = run
    on = exp.reflectivity(scans, errors='budget', between_scans=True)
    name = str(tmp_path / 'g')
    on.save(name, covariance='sidecar')
    path = name + '_ref.cov.json'
    plain, with_term = gls.load(path), gls.load(path, optional=('between_scan',))
    assert len(with_term.terms) == len(plain.terms) + 1
    assert gls.load(path, optional=True).terms[-1].name == 'between_scan'
    ref, _ = on.covariance()
    C_on = with_term.covariance('linear', model=ref.y).dense()
    C_off = plain.covariance('linear', model=ref.y).dense()
    assert np.all(np.diag(C_on) >= np.diag(C_off) * (1 - 1e-12)) and np.any(np.diag(C_on) > np.diag(C_off) * 1.01)
    want = np.diag(ref.sigma_meas ** 2) + (ref.W * ref.y[:, None]) @ ref.Sigma @ (ref.W * ref.y[:, None]).T
    assert np.allclose(C_on, want, rtol=1e-6, atol=0)
    with pytest.raises(ValueError, match='no optional term'):
        gls.load(path, optional=('nonesuch',))
