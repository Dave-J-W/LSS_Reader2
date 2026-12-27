"""The tier of a pull request, from the files it changes (`.github/scripts/change_tier.py`; AGENTS.md rule 14; the
owner, 2026-12-27: "Relax also the requirement to do tests when documentation is filed in repo, unless that is
required to keep naughty agents from making mistakes"): dated notes alone run no test, documentation alone runs the
tests that read documentation, anything else the whole quick suite."""
import importlib.util
import os
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location('change_tier', os.path.join(ROOT, '.github', 'scripts', 'change_tier.py'))
ct = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ct)


def test_the_tier_is_read_from_the_paths():
    note = 'docs/notes/2026-12-27-a-question.md'
    assert ct.tier([note]) == 'notes'
    assert ct.tier([note, 'docs/notes/2026-12-28-another.md']) == 'notes'
    assert ct.tier([note, 'docs/OUTPUT_DECISIONS.md']) == 'docs'          # a ledger: its tests run
    for doc in ('AGENTS.md', 'docs/HANDBOOK.md', 'docs/figures/x.png', '.claude/skills/merge-to-main/SKILL.md',
                'docs/notes/a note without a date.md'):
        assert ct.tier([doc]) == 'docs', doc
    assert ct.tier(['docs/manual/addendum.md']) == 'code'                 # every tooltip reads the Addendum
    for code in ('lss_core/divisor.py', 'tests/test_divisor.py', '.github/workflows/tests.yml', 'requirements.txt',
                 'tests/reference/legacy_export/README.md', 'lss_core/data/pilatus/x.md'):
        assert ct.tier([note, code]) == 'code', code
    assert ct.tier([]) == 'code'                                          # nothing to go by: everything runs
    assert ct.tier([note], named={note}) == 'docs'                        # a note the code names


def test_the_notes_the_code_names_are_known():
    named = ct.named_in_code()
    assert 'docs/notes/2026-11-28-join-checks.md' in named                # the old GUI's error window links it
    assert all(n.startswith('docs/') for n in named)
    assert ct.tier(['docs/notes/2026-11-28-join-checks.md'], named) == 'docs'


def test_the_tests_that_read_documentation():
    tests = ct.doc_tests()
    for t in ('tests/test_addendum_core.py', 'tests/test_uncertainty_account.py', 'tests/test_toolbox.py',
              'tests/test_expgui_parity.py', 'tests/test_gui_error_window.py', 'tests/test_change_tier.py'):
        assert t in tests, t
    assert 'tests/test_expgui_divide.py' not in tests                     # reads the Addendum only through tooltips
    assert all(os.path.exists(os.path.join(ROOT, t)) for t in tests)


def _git(root, *args):
    return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', *args], cwd=root,
                          check=True, capture_output=True, text=True).stdout.strip()


def _commit(root, files, message):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if text is None:
            path.unlink()
        else:
            path.write_text(text, encoding='utf-8')
    _git(root, 'add', '-A')
    _git(root, 'commit', '-q', '-m', message)
    return _git(root, 'rev-parse', 'HEAD')


def test_the_changed_files_come_from_git_and_a_move_out_of_the_code_counts_as_code(tmp_path):
    _git(tmp_path, 'init', '-q')
    base = _commit(tmp_path, {'lss_core/a.py': 'x = 1\n', 'docs/HANDBOOK.md': 'rules\n'}, 'base')
    note = _commit(tmp_path, {'docs/notes/2026-12-27-q.md': 'an answer\n'}, 'a note')
    assert ct.changed(base, note, root=str(tmp_path)) == ['docs/notes/2026-12-27-q.md']
    assert ct.tier(ct.changed(base, note, root=str(tmp_path))) == 'notes'
    doc = _commit(tmp_path, {'docs/HANDBOOK.md': 'rules, changed\n'}, 'the handbook')
    assert ct.tier(ct.changed(note, doc, root=str(tmp_path))) == 'docs'
    moved = _commit(tmp_path, {'lss_core/a.py': None, 'docs/a.py.md': 'x = 1\n'}, 'a file moved out of the code')
    assert sorted(ct.changed(doc, moved, root=str(tmp_path))) == ['docs/a.py.md', 'lss_core/a.py']
    assert ct.tier(ct.changed(doc, moved, root=str(tmp_path))) == 'code'
    with pytest.raises(subprocess.CalledProcessError):
        ct.changed('nosuchcommit', moved, root=str(tmp_path))


def test_main_prints_the_tier_and_any_doubt_runs_everything(capsys, monkeypatch):
    monkeypatch.setattr(ct, 'changed', lambda base, head: (_ for _ in ()).throw(
        subprocess.CalledProcessError(128, ['git', 'diff'])))
    assert ct.main(['tier', 'a', 'b']) == 0
    out = capsys.readouterr()
    assert out.out.splitlines() == ['tier=code', 'tests='] and 'the whole quick suite runs' in out.err
    monkeypatch.setattr(ct, 'changed', lambda base, head: ['docs/HANDBOOK.md'])
    assert ct.main(['tier', 'a', 'b']) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == 'tier=docs' and 'tests/test_change_tier.py' in lines[1]
    assert ct.main(['what']) == 2


def test_the_workflow_runs_the_tiers_and_waits_on_one_check():
    import yaml
    with open(os.path.join(ROOT, '.github', 'workflows', 'tests.yml'), encoding='utf-8') as f:
        jobs = yaml.safe_load(f)['jobs']
    assert 'change_tier.py tier' in jobs['changes']['steps'][-1]['run']
    assert jobs['shard']['needs'] == 'changes' and "tier == 'code'" in jobs['shard']['if']
    assert "needs.changes.result != 'success'" in jobs['shard']['if']          # the tier unread: everything runs
    assert "tier == 'docs'" in jobs['docs']['if'] and 'needs.changes.outputs.tests' in jobs['docs']['steps'][-1]['run']
    assert jobs['quick']['needs'] == ['changes', 'shard', 'docs', 'card']
