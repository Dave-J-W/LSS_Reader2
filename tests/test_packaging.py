"""Packaged builds (F46): the recipe bundles every file the program loads,
names the modules .ui files import, and the self-test a build runs passes
from source."""
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = os.path.join(ROOT, 'packaging', 'lss_reader.spec')


def _sources():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ('tests', 'build', 'dist', '.git', 'sample_data', 'docs')]
        for f in files:
            if f.endswith('.py'):
                yield os.path.join(base, f)


def test_recipe_bundles_every_resource_the_program_loads():
    text = open(SPEC).read()
    loaded = set()
    for p in _sources():
        loaded |= set(re.findall(r"resource\('([^']+)'\)", open(p, encoding='utf-8', errors='replace').read()))
    loaded.discard('mainwindow.py')        # only dated by the About box, which copes without it
    for name in sorted(loaded):
        assert name.endswith('.ui') or name in text, name     # .ui files: the *.ui glob
    assert "glob.glob(os.path.join(ROOT, '*.ui'))" in text
    assert 'C:\\\\' not in text and '/home/' not in text            # nothing machine-specific


def test_recipe_bundles_every_fitcore_table_and_module():
    """fitcore's modules read their tables beside them (data/*.json); a sync can bring a new one, and the frozen
    build lacked family_lines.json until 2026-12-14 because the recipe named fit_rules.json alone."""
    text = open(SPEC).read()
    data = os.path.join(ROOT, 'lss_core', 'fitcore', 'data')
    tables = [f for f in os.listdir(data) if not f.startswith('.')]
    assert tables and all(f.endswith('.json') for f in tables), tables      # the recipe's glob takes *.json
    assert "glob.glob(os.path.join(ROOT, 'lss_core', 'fitcore', 'data', '*.json'))" in text
    modules = [f[:-3] for f in os.listdir(os.path.join(ROOT, 'lss_core', 'fitcore'))
               if f.endswith('.py') and f != '__init__.py']
    named = [m for m in modules if "'%s'" % m in text or "fitcore.%s'" % m in text]
    assert sorted(named) == sorted(modules), sorted(set(modules) - set(named))


def test_recipe_names_the_custom_widget_modules():
    headers = set()
    for f in os.listdir(ROOT):
        if f.endswith('.ui'):
            headers |= set(re.findall(r'<header[^>]*>([^<]+)</header>', open(os.path.join(ROOT, f)).read()))
    text = open(SPEC).read()
    assert headers and all("'%s'" % h in text for h in headers), headers


def test_about_box_without_source_files(window, qapp, recorder, tmp_path, monkeypatch):
    """A packaged build has no .py files next to it (it raised before). Without a commit to show, About
    falls back to the file dates."""
    import mainwindow
    from lss_core import buildinfo
    monkeypatch.setattr(buildinfo, 'commit', lambda: None)
    (tmp_path / 'logo.png').write_bytes(b'x')
    monkeypatch.setattr(mainwindow, 'resource', lambda name: str(tmp_path / name))
    window.showAbout()
    assert recorder.exceptions == []
    assert any('Last Update' in m for m in recorder.messages)


def test_about_box_shows_the_release(window, recorder):
    """Help > About said "Version: 1.1", the original's number, until
    2026-11-26; it shows ``lss_core.__version__`` (2.0, the release plan's; 2.1.5 from 2026-12-08; 2.1.8 since
    2026-12-14, the owner's number for the release of main, #524)."""
    import lss_core
    window.showAbout()
    assert lss_core.__version__ == '2.1.8'
    assert any('Version: 2.1.8\n' in m for m in recorder.messages)
    assert not any('Version: 1.1' in m or 'Version: 2.0\n' in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_about_box_shows_the_commit_and_its_time(window, recorder, monkeypatch):
    """Help > About shows the commit and its time (owner, 2026-12-09), not the newest file date: an update
    rewrites only the files that changed, so that date was hours older than the version running."""
    import datetime
    from lss_core import buildinfo
    t = datetime.datetime(2026, 12, 9, 21, 9, tzinfo=datetime.timezone.utc)
    monkeypatch.setattr(buildinfo, 'commit', lambda: ('92f6a9cf', t.astimezone()))
    window.showAbout()
    shown = '92f6a9cf (%s)' % t.astimezone().strftime('%Y-%m-%d %H:%M')
    assert any('Commit: ' + shown in m and 'Last Update' not in m for m in recorder.messages)
    assert recorder.exceptions == []


def test_buildinfo_reads_the_build_file_then_git(tmp_path, monkeypatch):
    """A packaged build reads the line the build workflow wrote; a clone asks git (this checkout is one)."""
    import datetime
    from lss_core import buildinfo
    f = tmp_path / '_commit.txt'
    f.write_text('abcdef1234 2026-12-09T21:09:00+00:00\n')
    monkeypatch.setattr(buildinfo, 'COMMIT_FILE', str(f))
    sha, when = buildinfo.commit()
    assert sha == 'abcdef12'
    assert when.astimezone(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M') == '2026-12-09 21:09'
    assert buildinfo._parse('garbage') is None and buildinfo._parse('abc not-a-time') is None
    monkeypatch.setattr(buildinfo, 'COMMIT_FILE', str(tmp_path / 'none.txt'))
    got = buildinfo.commit()
    if got is not None:                        # git present (CI, a clone): HEAD's short hash
        head = subprocess.run(['git', '-C', ROOT, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout
        assert head.startswith(got[0])
        assert buildinfo.describe().startswith(got[0] + ' (')


@pytest.mark.slow
def test_self_test_passes_from_source(tmp_path):
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', LSS_SELFTEST_REPORT=str(tmp_path / 'r.txt'))
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'LSS_Reader.py'), '--self-test',
                        os.path.join(ROOT, 'sample_data', 'NX_school', '2026sep', '20260923'),
                        os.path.join(ROOT, 'tests', 'reference', 'legacy_export', 'nx_scans_6-9')],
                       cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (tmp_path / 'r.txt').read_text().strip().endswith('self-test passed')
    assert 'ORSO: written and read back' in (tmp_path / 'r.txt').read_text()     # orsopy bundled (#148)
    assert 'image panel (pyqtgraph): drawn' in (tmp_path / 'r.txt').read_text()  # pyqtgraph bundled (#468)
    assert 'spectra panel (pyqtgraph): drawn' in (tmp_path / 'r.txt').read_text()  # the MCA tab's (#475)
    assert 'Experiment layout: opened, ' in (tmp_path / 'r.txt').read_text()      # the window a start shows (the flip)


def test_every_runtime_requirement_is_pinned_for_the_builds():
    """#468: a library added to requirements.txt (pyqtgraph, #465) and not to the build's pins is missing from the
    packaged program, and only the build would show it."""
    def names(path, pinned=False):
        out = set()
        for line in open(path, encoding='utf-8'):
            line = line.split('#')[0].strip()
            if line:
                name = re.split(r'[<>=!~; \[]', line, 1)[0].lower().replace('_', '-')
                assert not pinned or '==' in line, '%s: pin %s exactly' % (os.path.basename(path), name)
                out.add(name)
        return out
    runtime = names(os.path.join(ROOT, 'requirements.txt'))
    build = names(os.path.join(ROOT, 'packaging', 'requirements-build.txt'), pinned=True)
    assert runtime - build == set(), 'add to packaging/requirements-build.txt: %s' % sorted(runtime - build)
