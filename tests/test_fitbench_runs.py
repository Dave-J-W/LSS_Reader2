"""Run entries: one per committed results folder (fitbench phase 2, task 2)."""
import csv

from fitbench import ROOT, matrix
from fitbench import registry as R

SCORE_FILES = ('scores.csv', 'series_scores.csv', 'zero.csv')


def _has_scores(folder):
    return any((folder / n).exists() for n in SCORE_FILES)


def _results_folders(study):
    """The study's committed results folders: each results entry with score files, or else each of its
    sub-folders with score files (a results entry that is a parent of run folders)."""
    out = []
    for r in study.results:
        p = ROOT / r
        if _has_scores(p):
            out.append(r)
        elif p.is_dir():
            out += sorted(r.rstrip('/') + '/' + c.name for c in p.iterdir() if c.is_dir() and _has_scores(c))
    return out


def _methods_in(folder):
    out = set()
    for n in SCORE_FILES:
        p = ROOT / folder / n
        if p.exists():
            with open(p, encoding='utf-8', newline='') as f:
                out |= {row['method'] for row in csv.DictReader(f)}
    return out


def _registry():
    from fitbench.registry import default_registry
    return default_registry()


def test_every_run_validates():
    reg = _registry()
    assert reg.runs, 'the default registry has no runs'
    assert reg.validate() == []


def test_run_problems_are_reported():
    from fitbench import runs
    reg = _registry()
    good = runs.RUNS[0]
    bad = R.Run(id=good.id, study='nosuchstudy', folder='docs/nosuchfolder', tool='tests/tools/nosuch.py',
                args=(), seed=1, sources=('nosource',), experiments=('noexperiment',),
                cells=(('synthetic', 'exafs'),), methods=('nosuchmethod',))
    reg2 = R.Registry(reg.sources, reg.axes, reg.experiments, reg.choices, reg.engines, reg.methods, reg.studies,
                      runs=reg.runs + (bad,))
    problems = '\n'.join(reg2.validate())
    for word in ('duplicate', 'nosuchstudy', 'nosuchfolder', 'nosuch.py', 'nosource', 'noexperiment',
                 'nosuchmethod', 'exafs'):
        assert word in problems, word


def test_a_run_method_outside_its_study_is_reported():
    from fitbench import runs
    reg = _registry()
    r = next(x for x in runs.RUNS if x.study == 'larch_kev')
    bad = R.Run(id='x', study=r.study, folder=r.folder, tool=r.tool, args=r.args, seed=r.seed,
                sources=r.sources, experiments=r.experiments, methods=r.methods + ('window',))
    reg2 = R.Registry(reg.sources, reg.axes, reg.experiments, reg.choices, reg.engines, reg.methods, reg.studies,
                      runs=reg.runs + (bad,))
    assert any("'window'" in p and 'larch_kev' in p for p in reg2.validate())


def test_every_committed_results_folder_has_exactly_one_run():
    reg = _registry()
    by_folder = {}
    for r in reg.runs:
        by_folder.setdefault(r.folder, []).append(r.id)
    expected = set()
    for st in reg.studies:
        for folder in _results_folders(st):
            expected.add(folder)
            assert len(by_folder.get(folder, [])) == 1, (st.id, folder, by_folder.get(folder))
            assert reg.by_id('runs', by_folder[folder][0]).study == st.id, folder
    assert set(by_folder) == expected


def test_each_runs_methods_are_its_folders_methods():
    for r in _registry().runs:
        assert set(r.methods) == _methods_in(r.folder), r.id
        assert len(set(r.methods)) == len(r.methods), r.id


def test_runs_name_their_seed_and_privacy():
    reg = _registry()
    for r in reg.runs:
        assert r.seed in (20261125, 20261129), r.id
        assert not any(a[1:2] == ':' or a.startswith(('/', '~')) for a in r.args), r.id   # no local path
    assert reg.by_id('runs', 'real_series_run').private
    assert reg.by_id('runs', 'tuning_tune').seed == 20261129
    assert reg.by_id('runs', 'tuning_blanks_tune').seed == 20261129
    assert reg.by_id('runs', 'shootout_run').seed == 20261125
    assert [r.id for r in reg.runs if r.private] == ['real_series_run']


def test_run_args_leave_out_out_and_jobs():
    for r in _registry().runs:
        assert '--out' not in r.args and '--jobs' not in r.args, r.id
        assert all(isinstance(a, str) for a in r.args), r.id


def test_run_entries_are_read_only_plain_data():
    import dataclasses
    from fitbench import runs
    r = runs.RUNS[0]
    assert all(not isinstance(getattr(r, f.name), dict) for f in dataclasses.fields(r))
    try:
        r.id = 'x'
    except dataclasses.FrozenInstanceError:
        pass
    else:
        raise AssertionError('Run is not frozen')


def test_covered_credits_curves_only_to_runs_with_curve_scores():
    reg = _registry()
    st = reg.by_id('studies', 'tuning_synthetic')
    own = tuple(r for r in reg.runs if r.study == st.id)
    sub = R.Registry(reg.sources, reg.axes, reg.experiments, reg.choices, reg.engines, reg.methods, (st,),
                     runs=own)
    on_curves = {m for s, x, m in matrix.covered(sub) if (s, x) == ('synthetic', 'xfntr')}
    want = set()
    for r in own:
        if (ROOT / r.folder / 'series_scores.csv').exists():
            want |= set(r.methods)
    assert on_curves == want
    assert len(on_curves) < len(st.methods) == 43


def test_covered_keeps_the_study_rule_without_runs():
    reg = _registry()
    st = reg.by_id('studies', 'pathologies')
    sub = R.Registry(reg.sources, reg.axes, reg.experiments, reg.choices, reg.engines, reg.methods, (st,))
    assert matrix.covered(sub) == {('synthetic', 'single_spectrum', m) for m in st.methods}
