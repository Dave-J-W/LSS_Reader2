"""The privacy guard at push time (``.githooks/push_guard.py``; ``docs/PRIVACY.md``). Run through real pushes to
a bare remote, it refuses what would publish a private name, a local path with an account name, a network share,
a folder on another drive or a private file. It lets through what the remote already has, and it shows what it
found only masked."""
import os
import shutil
import subprocess
import sys
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, '.githooks'))

import push_guard as g      # noqa: E402

# Put together here, so that this file holds nothing the guard refuses: it is pushed through the guard too
BS = '\\'
ACCOUNT_PATH = 'C:' + BS + 'Users' + BS + 'alice' + BS + 'run'
SHARE_PATH = BS * 2 + 'groupnas' + BS + 'beamtime'
DRIVE_PATH = 'Y:' + '/Group' + '/15xyz'
NAME = 'zebra_' + 'lipids_0601'
DATE = 'Mon Jun 03 ' + '12:34:56 2024'
LISTED = 'professor ' + 'quux'

pytestmark = pytest.mark.skipif(not shutil.which('git'), reason='no git')


@pytest.fixture
def clone(tmp_path):
    """A clone with both hooks on and a remote holding one public commit (with an account path published long
    ago); its private folder holds a SPEC file, frames beside it, and a terms file."""
    cfg = tmp_path / 'gitconfig'
    cfg.write_text('')
    env = {k: v for k, v in os.environ.items() if k not in ('LSS_PRIVACY_TERMS', 'GIT_DIR', 'GIT_WORK_TREE')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=str(cfg))
    work = tmp_path / 'work'

    def run(*args, cwd=None, check=True):
        r = subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *args], cwd=cwd or work,
                           capture_output=True, text=True, env=env)
        if check and r.returncode:
            raise AssertionError(r.stdout + r.stderr)
        return r

    run('init', '-q', '--bare', '-b', 'main', str(tmp_path / 'remote.git'), cwd=tmp_path)
    run('init', '-q', '-b', 'main', str(work), cwd=tmp_path)
    run('config', 'core.hooksPath', os.path.join(ROOT, '.githooks').replace('\\', '/'))
    run('config', 'lss.python', sys.executable.replace('\\', '/'))
    run('remote', 'add', 'origin', str(tmp_path / 'remote.git'))
    (work / '.gitignore').write_text('sample_data/private/\n')
    (work / 'docs').mkdir()
    (work / 'docs' / 'old.md').write_text('Published long ago: %s\n' % ACCOUNT_PATH)
    run('add', '.gitignore', 'docs/old.md')
    run('commit', '-q', '-m', 'public')
    run('push', '-q', '--no-verify', 'origin', 'main')
    run_dir = work / 'sample_data' / 'private' / 'run_2024a'
    (run_dir / 'pilatus').mkdir(parents=True)
    (run_dir / NAME).write_text('#F /data/2024/%s\n#E 1717\n#D %s\n#C header\n\n#S 1 ascan\n' % (NAME, DATE))
    (run_dir / 'pilatus' / (NAME + '_SCAN-12_0001.tif')).write_bytes(b'II*\x00')
    (work / 'sample_data' / 'private' / 'privacy_terms.txt').write_text('# names\n%s\n' % LISTED)
    run.work = work
    return run


def commit(run, path, content, message='change', *flags):
    p = run.work / path
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        p.write_bytes(content)
    else:
        p.write_text(content)
    run('add', '-f', path)
    run('commit', '-q', '-m', message, *flags)


def push(run):
    return run('push', 'origin', 'HEAD:main', check=False)


def remote_main(run):
    return run('ls-remote', 'origin', 'refs/heads/main').stdout.split()[0]


def test_a_clean_push_passes_and_says_what_it_read(clone):
    commit(clone, 'docs/new.md', 'Nothing private here, only C:' + BS + 'Python313 and /home/runner/work.\n')
    r = push(clone)
    assert r.returncode == 0, r.stderr
    assert 'nothing private found' in r.stderr and '1 new commits' in r.stderr


def test_a_name_from_the_private_folder_is_refused_and_shown_masked(clone):
    before = remote_main(clone)
    commit(clone, 'docs/new.md', 'Fine.\nData from %s, reduced.\n' % NAME.upper())
    r = push(clone)
    assert r.returncode != 0
    assert 'docs/new.md:2: a private name (z...1, 17 characters)' in r.stderr
    assert NAME not in r.stderr.lower()
    assert remote_main(clone) == before


def test_the_spec_date_and_a_listed_name_are_refused(clone):
    commit(clone, 'docs/a.md', 'Taken on %s.\n' % DATE)
    r = push(clone)
    assert r.returncode != 0 and 'docs/a.md:1' in r.stderr
    clone('reset', '-q', '--hard', 'HEAD~1')
    commit(clone, 'docs/b.md', 'Ask Professor Quux.\n')
    r = push(clone)
    assert r.returncode != 0 and 'docs/b.md:1: a private name' in r.stderr


@pytest.mark.parametrize('text, kind', [(ACCOUNT_PATH, 'an account name in a local path'),
                                        ('/home/' + 'alice/run', 'an account name in a local path'),
                                        (SHARE_PATH, 'a network share'),
                                        (DRIVE_PATH, 'a folder on a drive other than C')])
def test_local_paths_are_refused(clone, text, kind):
    commit(clone, 'tests/tool.py', 'DEFAULT = %r\n' % text)
    r = push(clone)
    assert r.returncode != 0 and 'tests/tool.py:1: ' + kind in r.stderr


def test_placeholders_pass(clone):
    commit(clone, 'docs/how.md', '\n'.join([
        'C:' + BS + 'Users' + BS + '<user>' + BS + 'x', 'C:/Users/%USERNAME%/x', '/home/runner/work/x',
        '/home/user/lss_reader2', '/Users/someone/x', BS * 2 + 'server' + BS + 'share', 'D:' + BS + 'data' + BS + 'run',
        'https://example.com/home/page', r'a regex \\d:\\d']) + '\n')
    r = push(clone)
    assert r.returncode == 0, r.stderr


def test_what_the_remote_already_has_is_not_flagged_again(clone):
    with open(clone.work / 'docs' / 'old.md', 'a') as f:
        f.write('A new line.\n')
    clone('commit', '-q', '-am', 'edit an old file')
    r = push(clone)
    assert r.returncode == 0, r.stderr


def test_a_name_added_then_removed_before_the_push_is_still_refused(clone):
    """Both commits are published, so the first one's file is too."""
    commit(clone, 'docs/x.md', 'Run %s.\n' % NAME)
    commit(clone, 'docs/x.md', 'Run (removed).\n')
    r = push(clone)
    assert r.returncode != 0 and 'docs/x.md:1: a private name' in r.stderr


def test_a_commit_message_is_read(clone):
    commit(clone, 'docs/y.md', 'fine\n', 'Notes on %s' % NAME)
    r = push(clone)
    assert r.returncode != 0 and 'the message of commit' in r.stderr


def test_a_zip_container_is_unpacked(clone, tmp_path):
    book = tmp_path / 'book.xlsx'
    with zipfile.ZipFile(book, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('xl/sharedStrings.xml', '<sst><si><t>%s</t></si></sst>' % LISTED.title())
    commit(clone, 'docs/book.xlsx', book.read_bytes())
    r = push(clone)
    assert r.returncode != 0 and 'docs/book.xlsx: a private name' in r.stderr


def test_a_private_file_that_went_past_the_commit_guard_is_refused(clone):
    clone('add', '-f', 'sample_data/private/run_2024a/' + NAME)
    clone('commit', '-q', '--no-verify', '-m', 'oops')
    r = push(clone)
    assert r.returncode != 0 and 'a file in a private folder' in r.stderr


def test_a_merge_of_the_remote_main_is_not_read_again(clone, tmp_path):
    """Another clone published a drive path (with --no-verify): merging it in brings nothing new to publish."""
    other = tmp_path / 'other'
    clone('clone', '-q', str(tmp_path / 'remote.git'), str(other), cwd=tmp_path)
    (other / 'docs' / 'theirs.md').write_text('Data on %s\n' % DRIVE_PATH)
    clone('add', 'docs/theirs.md', cwd=other)
    clone('commit', '-q', '--no-verify', '-m', 'theirs', cwd=other)
    clone('push', '-q', '--no-verify', 'origin', 'main', cwd=other)
    commit(clone, 'docs/mine.md', 'mine\n')
    clone('fetch', '-q', 'origin')
    clone('merge', '-q', '--no-edit', 'origin/main')
    r = push(clone)
    assert r.returncode == 0, r.stderr


def test_a_name_the_remote_already_holds_is_not_taken_from_the_folder(clone):
    """A private folder's name that main already publishes can't be taken back: it is left to the audit, so that
    every mention of it doesn't stop a push."""
    assert 'run_2024a' in g.folder_names(str(clone.work))
    commit(clone, 'docs/runs.md', 'The run_2024a folder.\n')
    clone('push', '-q', '--no-verify', 'origin', 'HEAD:main')
    clone('fetch', '-q', 'origin')
    assert 'run_2024a' not in g.folder_names(str(clone.work))
    commit(clone, 'docs/more.md', 'More on run_2024a.\n')
    assert push(clone).returncode == 0


def test_a_broken_terms_file_refuses_the_push(clone):
    """The guard fails closed."""
    with open(clone.work / 'sample_data' / 'private' / 'privacy_terms.txt', 'a') as f:
        f.write('re:(unclosed\n')
    commit(clone, 'docs/z.md', 'fine\n')
    r = push(clone)
    assert r.returncode != 0 and 'the check failed' in r.stderr and 'unclosed' not in r.stderr


def test_the_names_taken_from_the_private_folders(tmp_path):
    """The SPEC file's name, #F name and #D date, and folder names with a digit; not frames beside the SPEC file
    (named after it), not sessions' figures, not plain words or generic names."""
    priv = tmp_path / 'sample_data' / 'private'
    (priv / 'run_2024a' / 'pilatus').mkdir(parents=True)
    (priv / 'run_2024a' / NAME).write_text('#F /x/%s\n#D %s\n\n#S 1\n' % (NAME, DATE))
    (priv / 'run_2024a' / 'pilatus' / 'other_name_0602_SCAN-3_0000.tif').write_bytes(b'II*\x00')
    (priv / 'figures' / 'gid_survey_2026').mkdir(parents=True)
    (priv / 'isotherms').mkdir()
    (priv / 'anon').mkdir()
    (priv / 'privacy_terms.txt').write_text('')
    (priv / 'notes.md').write_text('#F not a header\n')
    names = g.folder_names(str(tmp_path))
    assert {NAME, DATE.lower(), 'run_2024a'} <= names
    assert not {n for n in names if 'other_name' in n or 'gid_survey' in n or n in ('isotherms', 'privacy_terms')}


def test_binary_files_are_searched_for_names_but_not_for_paths():
    scanner = g.Scanner([NAME])
    noise = b'\x89PNG\x00\x01 Q' + b':/abc ' + BS.encode() * 2 + b'ab' + BS.encode() + b'cd'
    assert g.counts_of(noise, scanner) == {}
    assert g.counts_of(b'\x00\x01' + NAME.encode(), scanner) == {('name', NAME): 1}
    assert g.counts_of(DRIVE_PATH.encode(), scanner) == {('drive', 'y:/group'): 1}


def test_findings_are_masked():
    assert g.mask('abcdef') == 'a...f, 6 characters'
    assert g.mask('ab') == '2 characters'
    assert NAME not in g.describe(('name', NAME))


def test_a_linked_worktree_checks_against_the_main_clones_private_folder(clone, tmp_path):
    """A worktree (``git worktree add``) has no private folder of its own; the guard reads the main clone's, and
    its terms file, so a worktree's push is refused for the same names."""
    wt = tmp_path / 'wt'
    clone('worktree', 'add', '-q', '-b', 'side', str(wt))
    assert not (wt / 'sample_data' / 'private').exists()
    assert {NAME, 'run_2024a'} <= g.folder_names(str(wt))
    (wt / 'docs' / 'leak.md').write_text('From %s and %s.\n' % (NAME, LISTED))
    clone('add', 'docs/leak.md', cwd=wt)
    clone('commit', '-q', '-m', 'leak', cwd=wt)
    r = clone('push', 'origin', 'HEAD:main', cwd=wt, check=False)
    assert r.returncode != 0 and NAME not in r.stderr and LISTED not in r.stderr


def test_a_push_checked_against_no_names_says_so(clone):
    """Where there is no terms file and no private folder (a cloud clone), the push goes through, and the guard
    says it looked only for local paths and shares."""
    shutil.rmtree(clone.work / 'sample_data')
    commit(clone, 'docs/fine.md', 'fine\n')
    r = push(clone)
    assert r.returncode == 0 and 'checked against no private names' in r.stderr, r.stderr
