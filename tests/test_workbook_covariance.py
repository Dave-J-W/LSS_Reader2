"""The workbook stores everything for a reflectivity (owner, 2026-12-02, #395, F66): with the R its covariance
(σ_meas, W, Σ, the scans' labels) and the provenance (factors, errors, the step covariance and each join's
joint-fit model), on the Maps sheet beside it, so that every export is made from the saved result. The 'cov'
export then writes the sidecars with no SPEC file, the same as the replay writes them.

Invariants: what is stored reads back exactly (the workbook's ~16 digits); a result saved without a covariance
(before 2026-12-02, or not a Ref Patch) still exports by replaying its recipe; the sidecars written from the
workbook match their text files (hand-off §2.3)."""
import json
import os

import numpy as np
import pytest

from lss_core import export, gls, workbook
from lss_core.experiment import Experiment


def _cov(n=5, k=3, seed=0, provenance=None):
    rng = np.random.default_rng(seed)
    A = rng.standard_normal((k, k)) * 0.01
    W = rng.random((n, k))
    return dict(sigma_meas=rng.random(n) * 1e-3 + 1e-4, W=W / W.sum(axis=1, keepdims=True), Sigma=A @ A.T,
                labels=['S%d' % (i + 1) for i in range(k)], provenance=provenance or {'fac': [1.0, 2.0, 3.0]})


def test_the_covariance_reads_back_exactly(tmp_path):
    path = str(tmp_path / 'book_reader.xlsx')
    wb = workbook.Workbook(path)
    big = {'join_models': [{'flags': ['x' * 50]} for _ in range(1000)], 'fac': [np.float64(1.5), np.int64(2)]}
    cv = _cov(provenance=big)                                   # its JSON is > 30000 characters: several cells
    assert len(json.dumps(big, default=float)) > workbook.PROVENANCE_CHUNK
    data = np.column_stack([np.linspace(0.01, 0.05, 5), np.ones(5), np.full(5, 0.01)])
    rid = wb.add_result('reflectivity', [1, 2, 3], data=data, columns=['Qz', 'R', 'dR'], label='R', covariance=cv)
    plain = wb.add_result('reflectivity', [1, 2, 3], data=data, columns=['Qz', 'R', 'dR'], label='R')
    with pytest.raises(ValueError, match='does not fit'):
        wb.add_result('reflectivity', [1], data=data[:4], label='R', covariance=cv)
    wb.save()
    again = workbook.Workbook(path)
    got = again.covariance(rid)
    for key in ('sigma_meas', 'W', 'Sigma'):
        assert np.allclose(got[key], cv[key], rtol=1e-15, atol=0), key
    assert got['labels'] == cv['labels'] and got['provenance']['join_models'] == big['join_models']
    assert got['provenance']['fac'] == [1.5, 2]
    assert again.covariance(plain) is None
    assert np.array_equal(again.data(rid), data)


def _saved(tmp_path, dataset, with_covariance=True):
    """The scripted default (joint) patch of synthetic scans 1 and 2, saved as the window saves it, with its
    covariance; the workbook written and opened again."""
    res = Experiment(dataset).reflectivity([1, 2])
    ref, _ = res.covariance()
    path = str(tmp_path / 'book' / 'sample_reader.xlsx')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wb = workbook.Workbook(path)
    cv = dict(sigma_meas=ref.sigma_meas, W=ref.W, Sigma=ref.Sigma, labels=ref.labels,
              provenance={k: v for k, v in ref.provenance.items() if k != 'kind'}) if with_covariance else None
    rid = wb.add_result('reflectivity', [1, 2], data=res.ref, columns=['Qz', 'R', 'dR'], label='R',
                        settings={'qc': res.settings['qc'], 'qoff': res.settings.get('qoff', 0.0)},
                        recipe='ref = exp.reflectivity([1, 2])', covariance=cv)
    wb.save()
    return res, workbook.Workbook(path), rid


def test_the_cov_export_needs_no_spec_file(dataset, tmp_path):
    res, wb, rid = _saved(tmp_path, dataset)
    script = str(tmp_path / 'script')
    res.save(script, covariance='sidecar')
    base = str(tmp_path / 'x')
    done = export.export_result(wb, rid, base, ('ref', 'rrf', 'cov'), save=False)       # no spec_file
    assert not done.missing, done.missing
    for end, txt in (('_ref.cov.json', '_ref.txt'), ('_rrf.cov.json', '_rrf.txt')):
        sc = gls.load(base + end)
        d = np.atleast_2d(np.loadtxt(base + txt))
        assert not sc.match_problems(d[:, 0], d[:, 1]), end
        a, b = gls.load(base + end), gls.load(script + end)
        for u, v in ((a.x, b.x), (a.y, b.y), (a.sigma_meas, b.sigma_meas), (a.term('stitch').weights,
                     b.term('stitch').weights), (a.term('stitch').cov, b.term('stitch').cov)):
            assert np.allclose(u, v, rtol=1e-13, atol=0)
    prov = next(t for t in json.load(open(base + '_ref.cov.json'))['terms'] if t['name'] == 'stitch')['provenance']
    assert prov['merge'] == 'coincident' and prov['joins'][0]['order'] >= 1     # the stitched output's (#379)
    # one saved without it still needs the SPEC file (replayed from its recipe)
    _r, wb2, rid2 = _saved(tmp_path / 'old', dataset, with_covariance=False)
    assert 'SPEC file is needed' in export.export_result(wb2, rid2, base, ('cov',), save=False).missing[0][1]


@pytest.mark.gui
def test_the_window_saves_the_covariance_with_the_r(window, qapp, recorder, dataset, tmp_path):
    """A Ref Patch saved in the workbook carries its covariance; a later export from that saved row, without
    the SPEC file, writes the sidecars the window's Export wrote."""
    from test_ref_export_golden import reduce_and_save
    w = window
    w.openSpecFile(fname=dataset)
    w.directory = str(tmp_path / 'out')
    os.makedirs(w.directory)
    qapp.processEvents()
    w.refCovarianceCheckBox.setChecked(True)
    out = str(tmp_path / 'exp' / 'win')
    os.makedirs(os.path.dirname(out))
    reduce_and_save(w, qapp, recorder, out, [0, 1], method=None, errors=None, ff=None)
    book = workbook.Workbook(w.workbookPath())
    rid = [r for r in book.results('reflectivity') if r['label'] == 'R'][-1]['id']
    cv = book.covariance(rid)
    assert cv is not None and cv['labels'] == ['S1', 'S2'] and cv['Sigma'].shape == (2, 2)
    assert cv['provenance']['joins'][0]['order'] >= 1       # the stitched output's joint fit (#379)
    later = str(tmp_path / 'later' / 'again')
    done = export.export_result(book, rid, later, ('ref', 'rrf', 'cov'))
    assert not done.missing, done.missing
    for end in ('_ref.cov.json', '_rrf.cov.json'):
        a, b = gls.load(later + end), gls.load(out + end)
        for u, v in ((a.x, b.x), (a.y, b.y), (a.sigma_meas, b.sigma_meas), (a.term('stitch').cov,
                                                                            b.term('stitch').cov)):
            assert np.allclose(u, v, rtol=1e-13, atol=0), end
    assert recorder.exceptions == []
