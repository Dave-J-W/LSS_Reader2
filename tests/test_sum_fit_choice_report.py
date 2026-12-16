"""``fitstudies.sum_fit_choice report``'s guard (``report_refusal``): it refuses, before writing anything, runs that
must not reach the committed study, and fails closed where it cannot tell (#441/#446, PR #29's
second review). Small run folders made here, no fits."""
import argparse
import os

from fitstudies import sum_fit_choice as sfc

PUBLIC_CASE = 'E10-f|Cu K|1000|0'


def _run(path, fitcore, blanks='public (the default set)', case=PUBLIC_CASE, blas=True):
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, 'series.csv'), 'w', encoding='utf-8') as f:
        f.write('part,case,rep\nsynthetic,w1_n600,0\nblanks,%s,0\n' % case)
    if blas:
        with open(os.path.join(path, 'blas.txt'), 'w', encoding='utf-8') as f:
            f.write('python x\nblas openblas Haswell\nOPENBLAS_CORETYPE (unset)\nfitcore %s\n%sseries 2, 1 s on 1 '
                    'processes\n' % (fitcore, 'blanks %s\n' % blanks if blanks is not None else ''))
    return str(path)


def _args(tmp_path, kernels='', **runs):
    d = dict(before=('before', sfc.BEFORE_REV, {}), after=('after', 'working tree', {}),
             grid=('grid', 'working tree, no line test', {}))
    d.update(runs)
    made = {k: _run(tmp_path / name, fc, **kw) for k, (name, fc, kw) in d.items()}
    return argparse.Namespace(before=made['before'], after=made['after'], grid_only=made['grid'],
                              kernels=kernels % made if kernels else '')


def test_the_studys_own_runs_pass(tmp_path):
    assert sfc.report_refusal(_args(tmp_path)) is None
    # runs made before blas.txt had its blanks line pass where every blank is the public set's
    assert sfc.report_refusal(_args(tmp_path, before=('b0', sfc.BEFORE_REV, dict(blanks=None)))) is None
    a = _args(tmp_path, kernels='after:x=%(after)s,grid:x=%(grid)s,before:x=%(before)s')
    assert sfc.report_refusal(a) is None


def test_a_run_whose_blanks_it_cannot_vouch_for_is_refused(tmp_path):
    no_blas = sfc.report_refusal(_args(tmp_path, after=('a1', '', dict(blas=False))))
    assert 'has no blas.txt' in no_blas
    private = sfc.report_refusal(_args(tmp_path, after=('a2', 'working tree', dict(blanks='private set (--blank-dir)'))))
    assert 'private set' in private
    other = sfc.report_refusal(_args(tmp_path, after=('a3', 'working tree', dict(blanks=None, case='W-1|Cu K|1000|0'))))
    assert "not the public set's" in other and 'W-1' not in other           # the private name is not repeated


def test_each_code_must_be_the_code_it_is_reported_as(tmp_path):
    assert 'is not at' in sfc.report_refusal(_args(tmp_path, before=('b1', 'working tree', {})))
    assert 'was run with --no-line-test' in sfc.report_refusal(
        _args(tmp_path, after=('a4', 'working tree, no line test', {})))
    assert 'was not run with --no-line-test' in sfc.report_refusal(_args(tmp_path, grid=('g1', 'working tree', {})))
    refused = sfc.report_refusal(_args(tmp_path, kernels='after:x=%(after)s,grid:x=%(after)s'))
    assert refused.startswith('--kernels grid:x') and 'was not run with --no-line-test' in refused
