"""The sidecar's optional top-level keys for a fitter's priors (#378; hand-off §2.6: optional keys need no version
bump and XModFit ignores keys it does not know): ``normalisation`` (the free overall scale's norm, its counting
error and the user's factor), ``qoff`` (the offset applied to _rrf, its error and how it was set) and ``sqz`` (the
Qz resolution fitted at the edge, the .ort's sQz, with its flags). None of them changes a number or a text file."""
import json

import numpy as np
import pytest

from lss_core import covariance_export as ce, export, gls, orso, workbook
from lss_core.experiment import Experiment


def _keys(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def test_the_script_writes_the_keys_and_xmodfit_still_loads(dataset, tmp_path):
    exp = Experiment(dataset)
    res = exp.reflectivity([1, 2], qoff=0.0003, norm_factor=2.5)
    name = str(tmp_path / 's')
    res.save(name, covariance='sidecar')
    plain = str(tmp_path / 'p')
    res.save(plain)
    for tag in ('ref', 'rrf'):
        d = _keys('%s_%s.cov.json' % (name, tag))
        n = d['normalisation']
        assert n['norm_factor'] == 2.5 and n['norm'] > 0 and 0 < n['norm_rel_err'] < 0.1
        assert d['qoff'] == {'value': 0.0003, 'error': None, 'method': 'user'}
        s = d['sqz']
        assert s['method'] == 'edge' and isinstance(s['flag'], list) and isinstance(s['usable'], bool)
        sc = gls.load('%s_%s.cov.json' % (name, tag))           # still a v1 file: the loader takes it
        t = np.atleast_2d(np.loadtxt('%s_%s.txt' % (name, tag)))
        assert not sc.match_problems(t[:, 0], t[:, 1])
        with open('%s_%s.txt' % (name, tag), 'rb') as f, open('%s_%s.txt' % (plain, tag), 'rb') as g:
            assert f.read() == g.read()                          # no file changes
    # sqz is the .ort's: the same edge fit on the same R
    ref, _ = res.covariance()
    want, _text = orso.edge_sqz(res.ref[:, :3], qc=res.settings['qc'], energy_kev=res.energy_kev)
    if want is None:
        assert not ref.parameters['sqz']['usable']
    else:
        assert ref.parameters['sqz']['usable'] and ref.parameters['sqz']['value'] == pytest.approx(want, rel=1e-12)
    assert exp.reflectivity([1, 2]).covariance()[0].parameters['qoff'] == {'value': 0.0, 'error': None,
                                                                          'method': 'none'}


def test_the_parameters_by_hand():
    cd = ce.CovData([0.01, 0.02, 0.03], [1.0, 0.5, 0.1], [0.01, 0.01, 0.005], np.ones((3, 1)), np.zeros((1, 1)),
                    ['S1'], None, {'norm': 123.0, 'norm_rel_err': 0.004, 'norm_factor': None, 'qoff': 0.0})
    p = ce.fit_parameters(cd, qoff=2e-4, qoff_err=ce.QOFF_SPREAD_BETWEEN_SERIES, qoff_method='edge fit', sqz=False)
    assert p == {'normalisation': {'norm': 123.0, 'norm_rel_err': 0.004, 'norm_factor': None},
                 'qoff': {'value': 2e-4, 'error': 7.8e-5, 'method': 'edge fit'}}
    ref, rrf = ce.with_parameters(cd, None, p)
    assert rrf is None and ce.sidecar_dict(ref)['qoff']['method'] == 'edge fit'
    assert ce.sidecar_dict(ref)['format'] == ce.FORMAT and ce.sidecar_dict(ref)['version'] == 1   # never overwritten


def test_the_workbook_keeps_them_and_the_export_writes_them(dataset, tmp_path):
    res = Experiment(dataset).reflectivity([1, 2], qoff=0.0003)
    ref, _ = res.covariance()
    path = str(tmp_path / 'b_reader.xlsx')
    wb = workbook.Workbook(path)
    cv = dict(sigma_meas=ref.sigma_meas, W=ref.W, Sigma=ref.Sigma, labels=ref.labels,
              provenance={k: v for k, v in ref.provenance.items() if k != 'kind'}, parameters=ref.parameters)
    rid = wb.add_result('reflectivity', [1, 2], data=res.ref, columns=['Qz', 'R', 'dR'], label='R',
                        settings={'qc': res.settings['qc'], 'qoff': 0.0003}, covariance=cv)
    wb.save()
    base = str(tmp_path / 'x')
    done = export.export_result(workbook.Workbook(path), rid, base, ('ref', 'rrf', 'cov'), save=False)
    assert not done.missing, done.missing
    for tag in ('ref', 'rrf'):
        d = _keys('%s_%s.cov.json' % (base, tag))
        assert d['qoff'] == ref.parameters['qoff'] and d['normalisation'] == pytest.approx(ref.parameters['normalisation'])


@pytest.mark.gui
def test_the_window_says_where_qoff_came_from(loaded, qapp, recorder, tmp_path):
    """Qoff typed: 'user', no error. Qoff set by itself: the way's name ('Qres and Qoff joint fit', 'edge fit',
    'roughness'; #864), its error at least the spread between series (7.8e-5, docs/studies/qoff_resolution_real)."""
    from types import SimpleNamespace
    from test_ref_export_golden import reduce_and_save
    w = loaded
    w.refCovarianceCheckBox.setChecked(True)
    out = str(tmp_path / 'a')
    reduce_and_save(w, qapp, recorder, out, [0, 1], method=None, errors=None, ff=None, qoff=0.0004)
    assert _keys(out + '_ref.cov.json')['qoff'] == {'value': 0.0004, 'error': None, 'method': 'user'}
    w.refQoffProposal = SimpleNamespace(ok=True, qoff=0.0004, sigma=2e-5, method='edge')
    w.refCovCache = None
    ref, _ = w.refCovData()
    assert ref.parameters['qoff'] == {'value': 0.0004, 'error': 7.8e-5, 'method': 'edge fit'}
    w.refQoffProposal = SimpleNamespace(ok=True, qoff=0.0004, sigma=9e-5, method='qres_qoff')
    w.refCovCache = w.refFitParametersCache = None
    ref, _ = w.refCovData()
    assert ref.parameters['qoff'] == {'value': 0.0004, 'error': 9e-5, 'method': 'Qres and Qoff joint fit'}
    assert recorder.exceptions == []
