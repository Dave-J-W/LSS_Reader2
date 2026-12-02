"""The Tools collection in the packaged build (owner, 2026-12-02: "Package them so that they work without
selecting a directory if possible ... include sample data with the built LSS reader distribution and use that
too, if a local data folder is needed ... make that obvious in the GUI so user can select either a spec file or
a top-level folder"): the data need of every item (``lss_toolbox.sources``), how a choice reaches the script,
the program running a tool through itself (``lss_toolbox.runtool``, ``LSS_Reader --run-tool``), and what the
build carries (``lss_toolbox.bundle``)."""
import os
import subprocess
import sys
import textwrap

import pytest

from lss_toolbox import ROOT, bundle, catalog, python_command, runner, sources

NX = os.path.join(ROOT, catalog.NX)


def _spec(actions):
    return {'actions': [dict(dest=d, options=o, kind=k, default=None, type=None, choices=None, nargs=n,
                             required=False, metavar=None, help='') for d, o, k, n in actions]}


ONE_SPEC = _spec([('spec', ['--spec'], 'store', None), ('out', ['--out'], 'store', None)])
APPEND_SPEC = _spec([('spec', ['--spec'], 'append', None)])
PATHS_SPEC = _spec([('paths', [], 'store', '*')])


def _item(**kw):
    base = dict(id='x', title='x', category='monitor', kind='text', script='tests/tools/x.py', data='any')
    base.update(kw)
    return catalog.Tool(**base)


def _archive(tmp_path):
    """A folder like a run's archive: SPEC files two levels down, other files, a hidden folder."""
    for rel in ('a/2026jan/day1', 'a/2026jan/day2', 'b/day3', '.hidden/day4'):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('#F %s\n#E 1\n' % p.name)
    (tmp_path / 'a' / 'notes.txt').write_text('not a SPEC file\n')
    (tmp_path / 'a' / 'image.tif').write_bytes(b'II*\x00')
    return tmp_path


def test_every_item_has_a_need():
    for t in catalog.TOOLS:
        assert sources.need(t) in (sources.NONE, sources.SAMPLE, sources.ONE, sources.MANY, sources.ABSENT), t.id


def test_needs_from_the_catalogue_and_the_parser():
    assert sources.need(_item(data='synthetic', spec_option=None)) == sources.NONE
    assert sources.need(_item(data='public', spec_option=None)) == sources.SAMPLE
    assert sources.need(_item(data='private', spec_option=None)) == sources.ABSENT
    assert sources.need(_item(spec_option='--spec'), ONE_SPEC) == sources.ONE
    assert sources.need(_item(spec_option='--spec'), APPEND_SPEC) == sources.MANY
    assert sources.need(_item(spec_option='paths'), PATHS_SPEC) == sources.MANY


def test_choices_put_the_shipped_sample_first():
    assert sources.choices(_item(spec_option='--spec'), ONE_SPEC) == (sources.SAMPLE_CHOICE, sources.FILES)
    assert sources.choices(_item(spec_option='paths'), PATHS_SPEC) == (sources.SAMPLE_CHOICE, sources.FILES,
                                                                       sources.FOLDER)
    # the owner's private data: no shipped default, the user's own files or folder only
    assert sources.choices(_item(spec_option='--spec', data='private'), APPEND_SPEC) == (sources.FILES,
                                                                                          sources.FOLDER)
    assert sources.choices(_item(data='synthetic'), None) == ()


def test_spec_files_search_an_archive(tmp_path):
    root = _archive(tmp_path)
    got = [os.path.relpath(p, root).replace(os.sep, '/') for p in sources.spec_files([str(root)])]
    assert got == ['a/2026jan/day1', 'a/2026jan/day2', 'b/day3']        # no hidden folder, no other files
    assert sources.spec_files([str(root / 'a' / 'notes.txt'), NX, NX]) == [NX]


def test_a_choice_becomes_arguments(tmp_path):
    root = _archive(tmp_path)
    one = _item(spec_option='--spec', defaults={'--spec': catalog.NX})
    assert sources.arguments(one, ONE_SPEC, sources.SAMPLE_CHOICE) == ({'--spec': catalog.NX}, None)
    assert sources.arguments(_item(spec_option='--spec'), ONE_SPEC, sources.SAMPLE_CHOICE) == ({'--spec': ''}, None)
    f = str(root / 'b' / 'day3')
    assert sources.arguments(one, ONE_SPEC, sources.FILES, [f]) == ({'--spec': f}, None)
    many = _item(spec_option='--spec')
    vals, _ = sources.arguments(many, APPEND_SPEC, sources.FOLDER, [str(root)])
    assert len(vals['--spec'].split()) == 3
    # a script that searches folders itself gets the folder
    walk = _item(spec_option='paths', takes_folders=True)
    assert sources.arguments(walk, PATHS_SPEC, sources.FOLDER, [str(root)]) == ({'paths': str(root)}, None)
    # a script without options: the SPEC file is the first free argument, the rest is kept
    free = _item(spec_option='free', free=catalog.NX + ' 6,7,8,9')
    assert sources.arguments(free, None, sources.FILES, [f]) == ({}, f + ' 6,7,8,9')
    assert sources.arguments(free, None, sources.SAMPLE_CHOICE) == ({}, catalog.NX + ' 6,7,8,9')


def test_a_choice_that_cannot_be_carried_says_why(tmp_path):
    many = _item(spec_option='--spec')
    with pytest.raises(ValueError, match='Choose'):
        sources.arguments(many, APPEND_SPEC, sources.FILES, [])
    (tmp_path / 'empty').mkdir()
    with pytest.raises(ValueError, match='No SPEC file'):
        sources.arguments(many, APPEND_SPEC, sources.FOLDER, [str(tmp_path / 'empty')])
    (tmp_path / 'x.txt').write_text('hello\n')
    with pytest.raises(ValueError, match='not a SPEC file'):
        sources.arguments(many, APPEND_SPEC, sources.FILES, [str(tmp_path / 'x.txt')])
    deep = tmp_path / ('d' * 200)
    for k in range(200):
        p = deep / ('%03d' % k) / ('spec' * 10)
        p.parent.mkdir(parents=True)
        p.write_text('#F x\n')
    with pytest.raises(ValueError, match='too many'):
        sources.arguments(many, APPEND_SPEC, sources.FOLDER, [str(deep)])


def test_a_run_writes_into_its_own_folder():
    """A run from the window writes into its run folder, never into the repository (the smoke run of
    2026-12-02 found two items whose default --out was their committed folder); in the packaged build the
    program's folder may not even be writable."""
    for t in catalog.TOOLS:
        for k, v in list(t.defaults.items()) + list(t.scratch_args.items()):
            if k in ('--out', '--outdir', '--output') and v:
                assert catalog.OUT in str(v), (t.id, k, v)


def test_the_packaged_build_offers_what_it_can_run():
    offered = bundle.items()
    ids = {t.id for t in offered}
    assert all(t.runnable and t.kind not in ('check', 'external') for t in offered)
    assert all(sources.need(t) != sources.ABSENT for t in offered)
    for t in catalog.TOOLS:
        if t.data == 'private' and not t.spec_option:
            assert t.id not in ids, t.id
    assert {'mca_fit_demo', 'burn_figures', 'monitor_distribution', 'synthetic_dataset'} <= ids
    assert all(sources.offered(t, packaged=False) for t in catalog.TOOLS)


def test_the_build_carries_the_tools_the_sample_and_their_inputs():
    src, data = bundle.source_files(), set(bundle.data_files())
    assert all(os.path.isfile(os.path.join(ROOT, p)) for p in src)
    for t in bundle.items():
        assert t.script in src, t.id
    assert catalog.NX in data and any(p.startswith('sample_data/pilatus1m_released/') for p in data)
    assert not [p for p in data | set(src) if p.startswith(bundle.PRIVATE)]
    for t in bundle.items():
        for p in t.inputs:
            if os.path.isfile(os.path.join(ROOT, p)) and not p.endswith('.py'):
                assert p in data, (t.id, p)
    mods = set(bundle.modules())
    assert {'lss_core.confidence', 'lss_core.fluorescence', 'scipy.stats'} <= mods
    assert not [m for m in mods if m.split('.')[0] in ('tests', 'pytest')]


def test_launch_runs_through_the_program_when_packaged(monkeypatch):
    path = os.path.join(ROOT, 'tests/tools/x.py')
    assert runner.launch('tests/tools/x.py', ['--out', 'o']) == (sys.executable, [path, '--out', 'o'])
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    assert runner.launch('tests/tools/x.py', ['--out', 'o']) == (sys.executable, ['--run-tool', path, '--out', 'o'])
    assert python_command(['-m', 'lss_toolbox.introspect']) == (sys.executable,
                                                                 ['--run-tool', '-m', 'lss_toolbox.introspect'])
    assert runner.command_text('tests/tools/x.py', []).startswith('LSS_Reader --run-tool ')


SPAWN = textwrap.dedent('''\
    import sys
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing as mp
    import helper_beside


    def square(x):
        return x * x


    if __name__ == '__main__':
        with ProcessPoolExecutor(2, mp_context=mp.get_context('spawn')) as ex:
            print('squares', sum(ex.map(square, range(10))), helper_beside.WORD)
        sys.exit(int(sys.argv[1]))
    ''')


@pytest.mark.parametrize('entry', [['-m', 'lss_toolbox.runtool'], [os.path.join(ROOT, 'LSS_Reader.py'), '--run-tool']])
def test_a_tool_runs_through_the_program(tmp_path, entry):
    """As the packaged build runs it: the script's folder is importable, its worker processes (started by spawn,
    as on Windows) find its functions by the module's name, its exit code comes back."""
    (tmp_path / 'spawn_tool.py').write_text(SPAWN)
    (tmp_path / 'helper_beside.py').write_text("WORD = 'beside'\n")
    r = subprocess.run([sys.executable] + entry + [str(tmp_path / 'spawn_tool.py'), '3'], cwd=ROOT,
                       capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen', MPLBACKEND='Agg'))
    assert r.returncode == 3, r.stderr
    assert 'squares 285 beside' in r.stdout


def test_a_module_runs_through_the_program():
    """The window reads the scripts' options with ``-m lss_toolbox.introspect`` (python_command)."""
    script = os.path.join(ROOT, 'tests/tools/monitor_witness.py')
    r = subprocess.run([sys.executable, '-m', 'lss_toolbox.runtool', '-m', 'lss_toolbox.introspect', script],
                       cwd=ROOT, capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, QT_QPA_PLATFORM='offscreen', MPLBACKEND='Agg'))
    assert r.returncode == 0, r.stderr
    assert script in r.stdout.strip().splitlines()[-1]
